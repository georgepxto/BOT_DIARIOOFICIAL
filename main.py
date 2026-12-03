import os
import logging
import shutil
from datetime import time, timezone, timedelta, datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

import config
from scraper import search_all_keywords, search_diario
from pdf_processor import process_result
from user_manager import (
    register_user, get_user_keywords, add_user_keyword, 
    remove_user_keyword, get_all_active_users, get_all_keywords_with_users
)

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def load_history():
    """Load history of notified results to avoid duplicates."""
    if os.path.exists(config.HISTORY_FILE):
        with open(config.HISTORY_FILE, "r", encoding='utf-8') as f:
            return set(line.strip() for line in f if line.strip())
    return set()

def save_to_history(item_key):
    """Save a result key to history."""
    with open(config.HISTORY_FILE, "a", encoding='utf-8') as f:
        f.write(f"{item_key}\n")

def is_valid_date(edition_text):
    """Check if the edition date is valid (not in the future)."""
    try:
        # Extract date from edition text (format: "23 de 03/02/2026, em 'EDITAIS'.")
        if " de " in edition_text:
            date_part = edition_text.split(" de ")[1].split(",")[0].strip()  # Get "03/02/2026"
            # Parse date (DD/MM/YYYY)
            date_obj = datetime.strptime(date_part, "%d/%m/%Y")
            today = datetime.now()
            
            # Allow dates up to today, but not future dates
            if date_obj.date() > today.date():
                logger.warning(f"Blocking future date: {date_part} from edition: {edition_text}")
                return False
        return True
    except Exception as e:
        logger.error(f"Error validating date from '{edition_text}': {e}")
        return True  # If we can't parse it, allow it through

MAX_RESULTS_PER_SEARCH = 10

def result_key(result):
    return f"{result['keyword']}_{result['edition']}_{result.get('pdf_path', '')}"

async def send_publication(bot, chat_id, result, data, title=None):
    """Send the notification message and the PDF for a verified result."""
    msg_lines = [title, ""] if title else []
    msg_lines += [
        "📰 Diário Oficial do Piauí",
        f"📅 Edição: {result['edition']}",
        f"🔑 Palavra-chave: {result['keyword']}",
    ]
    if data.get("occurrences"):
        msg_lines.append(f"📝 Ocorrências: {data['occurrences']}")
    if data.get("pages"):
        msg_lines.append(f"📖 Página(s): {', '.join(map(str, data['pages']))}")
    if data.get("status") == "no_text":
        msg_lines.append("⚠️ PDF sem texto pesquisável: não foi possível confirmar o termo, confira manualmente.")
    if data.get("pdf_url"):
        msg_lines.append(f"📎 Link: {data['pdf_url']}")

    await bot.send_message(chat_id=chat_id, text="\n".join(msg_lines))

    pdf_path = data.get("pdf_path")
    if pdf_path and os.path.exists(pdf_path):
        caption = (f"PDF com '{result['keyword']}' destacado" if data.get("status") == "found"
                   else "PDF original (sem destaque)")
        with open(pdf_path, 'rb') as doc:
            await bot.send_document(chat_id=chat_id, document=doc, caption=caption)

def discarded_note(discarded):
    if not discarded:
        return ""
    return f"\n{discarded} resultado(s) do site descartado(s): o termo exato não aparece no PDF."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /start command."""
    chat_id = update.effective_chat.id
    user_first_name = update.effective_user.first_name
    username = update.effective_user.username
    
    logger.info(f"User {user_first_name} ({chat_id}) started the bot.")
    
    is_new_user = register_user(chat_id, username, user_first_name)
    user_keywords = get_user_keywords(chat_id)
    
    if is_new_user:
        await update.message.reply_text(
            f"Olá, {user_first_name}! 👋\n\n"
            f"Bem-vindo ao *Bot do Diário Oficial do Piauí*!\n\n"
            f"📋 *Suas palavras-chave:* Nenhuma ainda\n\n"
            f"Para começar, adicione palavras-chave que deseja monitorar:\n"
            f"`/adicionar Nome da Empresa`\n\n"
            f"🛠️ *Comandos disponíveis:*\n"
            f"/help - Mostrar ajuda completa\n"
            f"/buscar - Busca manual\n"
            f"/pesquisar - Pesquisar termo específico\n"
            f"/adicionar - Adicionar palavra-chave\n"
            f"/remover - Remover palavra-chave\n"
            f"/palavras - Listar suas palavras-chave\n\n"
            f"⏰ Pesquisa automática: *12:00 (Brasília)*",
            parse_mode='Markdown'
        )
    else:
        if user_keywords:
            keywords_list = "\n".join([f"• {kw}" for kw in user_keywords])
            await update.message.reply_text(
                f"Olá novamente, {user_first_name}! ✅\n\n"
                f"📋 *Suas palavras-chave:*\n{keywords_list}\n\n"
                f"Digite /help para ver os comandos disponíveis.",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                f"Olá novamente, {user_first_name}! ✅\n\n"
                f"📋 *Suas palavras-chave:* Nenhuma ainda\n\n"
                f"Adicione com: `/adicionar Nome da Empresa`",
                parse_mode='Markdown'
            )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /help command - show all available commands."""
    chat_id = update.effective_chat.id
    keywords = get_user_keywords(chat_id)
    active_users = get_all_active_users()
    
    # Build keywords list
    if keywords:
        keywords_list = "\n".join([f"• {kw}" for kw in keywords])
    else:
        keywords_list = "_Nenhuma palavra cadastrada_"
    
    help_text = (
        "🏛️ *Bot do Diário Oficial do Piauí*\n\n"
        "Bem-vindo! Este bot pesquisa palavras-chave no Diário Oficial do Estado do Piauí.\n\n"
        "*Comandos disponíveis:*\n"
        "/start - Exibe mensagem de boas-vindas\n"
        "/help - Mostra esta ajuda\n"
        "/buscar - Busca suas palavras-chave cadastradas\n"
        "/pesquisar <termo> - Pesquisa um termo específico\n"
        "/adicionar <termo> - Adiciona uma palavra-chave\n"
        "/remover <termo> - Remove uma palavra-chave\n"
        "/palavras - Lista suas palavras-chave\n\n"
        "*Suas palavras-chave atuais:*\n"
        f"{keywords_list}\n\n"
        "⏰ *Pesquisa automática:* Diariamente às 12:00\n"
        f"👥 *Usuários ativos:* {len(active_users)}\n\n"
        "Use /buscar para pesquisar agora!"
    )
    
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /buscar command - triggers immediate search with user's keywords."""
    chat_id = update.effective_chat.id
    keywords = get_user_keywords(chat_id)
    
    if not keywords:
        await update.message.reply_text(
            "❌ Você não tem palavras-chave cadastradas.\n\n"
            "Use `/adicionar <termo>` para adicionar.",
            parse_mode='Markdown'
        )
        return
    
    await update.message.reply_text(f"🔍 Iniciando busca manual com {len(keywords)} palavras-chave...")
    
    # Ensure temp directory exists
    os.makedirs(config.TEMP_DIR, exist_ok=True)
    
    results = search_all_keywords(keywords)
    
    if not results:
        await update.message.reply_text("Nenhum resultado encontrado para as palavras-chave.")
        return
    
    history = load_history()
    candidates = []
    for result in results:
        key = result_key(result)
        if key not in history:
            history.add(key)
            candidates.append(result)
    
    if not candidates:
        await update.message.reply_text("Não há novos resultados desde a última busca.")
        return
    
    await update.message.reply_text(
        f"🔎 O site retornou {len(candidates)} nova(s) edição(ões). Conferindo o termo em cada PDF..."
    )
    
    sent = 0
    discarded = 0
    for result in candidates:
        if sent >= MAX_RESULTS_PER_SEARCH:
            break
        try:
            data = process_result(result, config.TEMP_DIR)
            if data["status"] == "download_failed":
                logger.warning(f"Download failed, will retry later: {result_key(result)}")
                continue
            save_to_history(result_key(result))
            if data["status"] == "not_found":
                discarded += 1
                continue
            await send_publication(context.bot, chat_id, result, data)
            sent += 1
        except Exception as e:
            logger.error(f"Error processing result: {e}")
    
    cleanup_temp()
    await update.message.reply_text(
        f"✅ Busca concluída! {sent} publicação(ões) confirmada(s).{discarded_note(discarded)}"
    )

async def pesquisar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /pesquisar <termo> command - search for a specific term."""
    chat_id = update.effective_chat.id
    
    # Get the search term from the command arguments
    if not context.args:
        await update.message.reply_text(
            "❌ Por favor, forneça um termo para pesquisar.\n"
            "Exemplo: `/pesquisar Convita`",
            parse_mode='Markdown'
        )
        return
    
    search_term = " ".join(context.args)
    await update.message.reply_text(f"🔍 Pesquisando por: *{search_term}*\n\nIsso pode demorar um pouco...", parse_mode='Markdown')
    
    # Ensure temp directory exists
    os.makedirs(config.TEMP_DIR, exist_ok=True)
    
    results = search_diario(search_term)
    
    if not results:
        await update.message.reply_text(f"Nenhum resultado encontrado para '{search_term}'.")
        cleanup_temp()
        return
    
    await update.message.reply_text(
        f"🔎 O site retornou {len(results)} edição(ões) para '{search_term}'. Conferindo o termo em cada PDF..."
    )
    
    sent = 0
    discarded = 0
    for result in results:
        if sent >= MAX_RESULTS_PER_SEARCH:
            break
        try:
            data = process_result(result, config.TEMP_DIR)
            if data["status"] == "download_failed":
                logger.warning(f"Download failed: {result_key(result)}")
                continue
            if data["status"] == "not_found":
                discarded += 1
                continue
            await send_publication(context.bot, chat_id, result, data)
            sent += 1
        except Exception as e:
            logger.error(f"Error processing result: {e}")
    
    cleanup_temp()
    await update.message.reply_text(
        f"✅ Pesquisa concluída! {sent} publicação(ões) confirmada(s).{discarded_note(discarded)}"
    )

async def adicionar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /adicionar <termo> command - add a keyword for this user."""
    chat_id = update.effective_chat.id
    
    if not context.args:
        await update.message.reply_text(
            "❌ Por favor, forneça um termo para adicionar.\n"
            "Exemplo: `/adicionar Minha Empresa`",
            parse_mode='Markdown'
        )
        return
    
    keyword = " ".join(context.args)
    
    if add_user_keyword(chat_id, keyword):
        keywords_list = "\n".join([f"• {kw}" for kw in get_user_keywords(chat_id)])
        await update.message.reply_text(
            f"✅ Palavra-chave *{keyword}* adicionada com sucesso!\n\n"
            f"📋 Suas palavras-chave:\n{keywords_list}",
            parse_mode='Markdown'
        )
        logger.info(f"User {chat_id} added keyword: {keyword}")
    else:
        await update.message.reply_text(
            f"⚠️ A palavra-chave *{keyword}* já existe na sua lista.",
            parse_mode='Markdown'
        )

async def remover(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /remover <termo> command - remove a keyword for this user."""
    chat_id = update.effective_chat.id
    
    if not context.args:
        await update.message.reply_text(
            "❌ Por favor, forneça um termo para remover.\n"
            "Exemplo: `/remover Minha Empresa`",
            parse_mode='Markdown'
        )
        return
    
    keyword = " ".join(context.args)
    
    if remove_user_keyword(chat_id, keyword):
        keywords = get_user_keywords(chat_id)
        if keywords:
            keywords_list = "\n".join([f"• {kw}" for kw in keywords])
            await update.message.reply_text(
                f"✅ Palavra-chave *{keyword}* removida com sucesso!\n\n"
                f"📋 Suas palavras-chave:\n{keywords_list}",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                f"✅ Palavra-chave *{keyword}* removida com sucesso!\n\n"
                f"📋 Você não tem mais palavras-chave cadastradas.",
                parse_mode='Markdown'
            )
        logger.info(f"User {chat_id} removed keyword: {keyword}")
    else:
        await update.message.reply_text(
            f"❌ A palavra-chave *{keyword}* não foi encontrada na sua lista.",
            parse_mode='Markdown'
        )

async def palavras(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /palavras command - list user's keywords."""
    chat_id = update.effective_chat.id
    keywords = get_user_keywords(chat_id)
    
    if keywords:
        keywords_list = "\n".join([f"{i+1}. {kw}" for i, kw in enumerate(keywords)])
        await update.message.reply_text(
            f"📋 *Suas palavras-chave ({len(keywords)}):*\n\n{keywords_list}",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            "⚠️ Você não tem palavras-chave cadastradas.\n"
            "Use `/adicionar <termo>` para adicionar.",
            parse_mode='Markdown'
        )

async def check_updates(context: ContextTypes.DEFAULT_TYPE):
    """Scheduled job to check for new publications for all users."""
    logger.info("Starting scheduled check...")
    
    # Get all keywords and which users want them
    keywords_map = get_all_keywords_with_users()
    
    if not keywords_map:
        logger.info("No keywords registered by any user. Skipping check.")
        return
    
    # Get unique keywords to search
    unique_keywords = [data["keyword"] for data in keywords_map.values()]
    logger.info(f"Searching for {len(unique_keywords)} unique keywords across all users")
    
    # Notify all active users that search is starting
    active_users = get_all_active_users()
    for chat_id in active_users:
        try:
            await context.bot.send_message(chat_id=chat_id, text="🔍 Iniciando pesquisa automática...")
        except Exception as e:
            logger.error(f"Failed to send start message to {chat_id}: {e}")
    
    # Ensure temp directory exists
    os.makedirs(config.TEMP_DIR, exist_ok=True)
    
    history = load_history()
    results = search_all_keywords(unique_keywords)
    
    # Filter out invalid dates (future dates)
    valid_results = []
    for result in results:
        if is_valid_date(result['edition']):
            valid_results.append(result)
        else:
            logger.warning(f"Filtered out result with invalid/future date: {result['edition']}")
    
    results = valid_results
    
    # Track results per user
    sent_per_user = {chat_id: 0 for chat_id in active_users}
    total_sent = 0
    discarded = 0
    seen = set()
    
    for result in results:
        key = result_key(result)
        if key in history or key in seen:
            continue
        seen.add(key)
        
        keyword_data = keywords_map.get(result['keyword'].lower())
        recipients = [c for c in keyword_data["users"] if c in sent_per_user] if keyword_data else []
        if not recipients:
            continue
        
        try:
            data = process_result(result, config.TEMP_DIR)
        except Exception as e:
            logger.error(f"Error processing result {key}: {e}")
            continue
        
        if data["status"] == "download_failed":
            logger.warning(f"Download failed, will retry on next check: {key}")
            continue
        
        history.add(key)
        save_to_history(key)
        
        if data["status"] == "not_found":
            discarded += 1
            logger.info(f"Discarded false positive: {key}")
            continue
        
        logger.info(f"New result to notify: {key}")
        for chat_id in recipients:
            try:
                await send_publication(context.bot, chat_id, result, data, title="🚨 Nova publicação encontrada!")
                sent_per_user[chat_id] += 1
                total_sent += 1
            except Exception as e:
                logger.error(f"Error sending result to {chat_id}: {e}")
    
    for chat_id, count in sent_per_user.items():
        if count:
            text = f"✅ Pesquisa automática concluída! {count} novo(s) resultado(s) encontrado(s)."
        else:
            text = "✅ Pesquisa automática concluída. Nenhum novo resultado para suas palavras-chave."
        try:
            await context.bot.send_message(chat_id=chat_id, text=text)
        except Exception as e:
            logger.error(f"Failed to send completion message to {chat_id}: {e}")
    
    cleanup_temp()
    logger.info(f"Scheduled check finished. Notifications sent: {total_sent}, false positives discarded: {discarded}")

def cleanup_temp():
    """Clean up temporary files."""
    try:
        if os.path.exists(config.TEMP_DIR):
            shutil.rmtree(config.TEMP_DIR)
            os.makedirs(config.TEMP_DIR, exist_ok=True)
    except Exception as e:
        logger.error(f"Error cleaning temp directory: {e}")

def main():
    """Start the bot."""
    if not config.TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN is not set.")
        return

    application = Application.builder().token(config.TELEGRAM_TOKEN).build()

    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("buscar", buscar))
    application.add_handler(CommandHandler("pesquisar", pesquisar))
    application.add_handler(CommandHandler("adicionar", adicionar))
    application.add_handler(CommandHandler("remover", remover))
    application.add_handler(CommandHandler("palavras", palavras))

    # Add scheduled job
    job_queue = application.job_queue
    
    # Run initial check after 10 seconds (to give bot time to connect)
    job_queue.run_once(check_updates, 10)
    
    # Brasilia timezone (UTC-3)
    brasilia_tz = timezone(timedelta(hours=-3))
    
    # Run daily at noon (12:00) Brasilia time
    noon_brasilia = time(hour=12, minute=0, second=0, tzinfo=brasilia_tz)
    job_queue.run_daily(check_updates, time=noon_brasilia)
    
    logger.info("Bot started. Polling for updates...")
    
    # Show active users and keywords count
    active_users = get_all_active_users()
    keywords_map = get_all_keywords_with_users()
    logger.info(f"Active users: {len(active_users)}")
    logger.info(f"Total unique keywords: {len(keywords_map)}")
    logger.info("Pesquisa automática agendada para 12:00 (horário de Brasília)")
    
    application.run_polling()

if __name__ == "__main__":
    main()
