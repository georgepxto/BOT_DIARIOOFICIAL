import os
import logging
import shutil
from datetime import time, timezone, timedelta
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
            f"/listar - Listar suas palavras-chave\n\n"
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
    keywords_count = len(get_user_keywords(chat_id))
    
    help_text = (
        "🤖 *Bot do Diário Oficial do Piauí*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "📝 *COMANDOS DE BUSCA:*\n\n"
        "🔹 /buscar\n"
        "   Realiza busca manual com suas palavras-chave.\n\n"
        "🔹 /pesquisar <termo>\n"
        "   Pesquisa um termo específico (não precisa estar cadastrado).\n"
        "   _Exemplo: /pesquisar Prefeitura de Teresina_\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚙️ *GERENCIAR SUAS PALAVRAS-CHAVE:*\n\n"
        "🔹 /adicionar <termo>\n"
        "   Adiciona uma palavra-chave às suas buscas.\n"
        "   _Exemplo: /adicionar Minha Empresa LTDA_\n\n"
        "🔹 /remover <termo>\n"
        "   Remove uma palavra-chave da sua lista.\n"
        "   _Exemplo: /remover Minha Empresa LTDA_\n\n"
        "🔹 /listar\n"
        "   Lista todas as suas palavras-chave.\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "ℹ️ *INFORMAÇÕES:*\n\n"
        "🔹 /start - Iniciar/reiniciar o bot\n"
        "🔹 /help - Mostrar esta ajuda\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 *Suas palavras-chave:* {keywords_count}\n"
        "⏰ *Pesquisa automática:* Diária às 12:00 (Brasília)"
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
    
    # Filter out already sent results
    history = load_history()
    new_results = []
    for result in results:
        key = f"{result['keyword']}_{result['edition']}_{result.get('pdf_path', '')}"
        if key not in history:
            new_results.append(result)
            history.add(key)  # Add to set in memory to prevent duplicates within same search
            save_to_history(key)
    
    if not new_results:
        await update.message.reply_text("Não há novos resultados desde a última busca.")
        return
    
    await update.message.reply_text(f"✅ Encontrados {len(new_results)} novos resultados! Processando...")
    
    for result in new_results[:10]:  # Limit to 10 results to avoid flooding
        try:
            process_result_data = process_result(result, config.TEMP_DIR)
            highlighted_pdf = process_result_data.get('pdf_path')
            pdf_url = process_result_data.get('pdf_url')
            pages = process_result_data.get('pages', [])
            
            # Build message - only include link if download was successful
            msg_lines = [
                "📰 *Diário Oficial do Piauí*",
                f"📅 Edição: {result['edition']}",
                f"🔑 Palavra-chave: `{result['keyword']}`",
                f"📝 Ocorrências: {result['matches']}"
            ]
            
            # Add pages information if found
            if pages:
                pages_str = ", ".join(map(str, pages))
                msg_lines.append(f"📖 Página(s): {pages_str}")
            
            # Add link if download was successful
            if pdf_url:
                msg_lines.append(f"📎 Link: {pdf_url}")
            else:
                msg_lines.append("📎 PDF: Enviado em anexo (link indisponível)")
            
            msg = "\n".join(msg_lines)
            # Don't use parse_mode to avoid Markdown interpreting underscores in URLs
            await context.bot.send_message(chat_id=chat_id, text=msg)
            
            if highlighted_pdf and os.path.exists(highlighted_pdf):
                with open(highlighted_pdf, 'rb') as doc:
                    await context.bot.send_document(chat_id=chat_id, document=doc, 
                        caption=f"PDF com '{result['keyword']}' destacado")
                    
        except Exception as e:
            logger.error(f"Error processing result: {e}")
    
    # Cleanup
    cleanup_temp()
    await update.message.reply_text("✅ Busca concluída!")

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
    
    await update.message.reply_text(f"✅ Encontrados {len(results)} resultados para '{search_term}'!")
    
    # Limit to 10 results to avoid flooding
    for result in results[:10]:
        try:
            process_result_data = process_result(result, config.TEMP_DIR)
            highlighted_pdf = process_result_data.get('pdf_path')
            pdf_url = process_result_data.get('pdf_url')
            pages = process_result_data.get('pages', [])
            
            logger.info(f"Result from process_result - pdf_url: {pdf_url}")
            logger.info(f"Original result pdf_url: {result.get('pdf_url')}")
            
            # Build message - only include link if download was successful
            msg_lines = [
                "📰 *Diário Oficial do Piauí*",
                f"📅 Edição: {result['edition']}",
                f"🔑 Termo: `{result['keyword']}`"
            ]
            
            # Add pages information if found
            if pages:
                pages_str = ", ".join(map(str, pages))
                msg_lines.append(f"📖 Página(s): {pages_str}")
            
            # Add link if download was successful
            if pdf_url:
                msg_lines.append(f"📎 Link: {pdf_url}")
            else:
                msg_lines.append("📎 PDF: Enviado em anexo (link indisponível)")
            
            msg = "\n".join(msg_lines)
            # Don't use parse_mode to avoid Markdown interpreting underscores in URLs
            await context.bot.send_message(chat_id=chat_id, text=msg)
            
            if highlighted_pdf and os.path.exists(highlighted_pdf):
                with open(highlighted_pdf, 'rb') as doc:
                    await context.bot.send_document(chat_id=chat_id, document=doc, 
                        caption=f"PDF com '{result['keyword']}' destacado")
                    
        except Exception as e:
            logger.error(f"Error processing result: {e}")
    
    cleanup_temp()
    await update.message.reply_text("✅ Pesquisa concluída!")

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

async def listar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /listar command - list user's keywords."""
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
    
    # Track results per user
    user_results = {chat_id: [] for chat_id in active_users}
    
    for result in results:
        keyword_lower = result['keyword'].lower()
        
        # Create unique key for this result
        key = f"{result['keyword']}_{result['edition']}_{result.get('pdf_path', '')}"
        if key in history:
            continue  # Skip already notified
        
        history.add(key)
        save_to_history(key)
        
        # Find which users want this keyword
        if keyword_lower in keywords_map:
            for chat_id in keywords_map[keyword_lower]["users"]:
                if chat_id in user_results:
                    user_results[chat_id].append(result)
    
    # Process and send results to each user
    total_sent = 0
    for chat_id, user_result_list in user_results.items():
        if not user_result_list:
            try:
                await context.bot.send_message(chat_id=chat_id, text="✅ Pesquisa automática concluída. Nenhum novo resultado para suas palavras-chave.")
            except Exception as e:
                logger.error(f"Failed to send completion message to {chat_id}: {e}")
            continue
        
        for result in user_result_list:
            try:
                process_result_data = process_result(result, config.TEMP_DIR)
                highlighted_pdf = process_result_data.get('pdf_path')
                pdf_url = process_result_data.get('pdf_url')
                pages = process_result_data.get('pages', [])
                
                # Build message
                msg_lines = [
                    "🚨 *Nova publicação encontrada!*",
                    "",
                    "📰 *Diário Oficial do Piauí*",
                    f"📅 Edição: {result['edition']}",
                    f"🔑 Palavra-chave: {result['keyword']}",
                    f"📝 Ocorrências: {result['matches']}"
                ]
                
                if pages:
                    pages_str = ", ".join(map(str, pages))
                    msg_lines.append(f"📖 Página(s): {pages_str}")
                
                if pdf_url:
                    msg_lines.append(f"📎 Link: {pdf_url}")
                else:
                    msg_lines.append("📎 PDF: Enviado em anexo (link indisponível)")
                
                msg = "\n".join(msg_lines)
                
                await context.bot.send_message(chat_id=chat_id, text=msg)
                
                if highlighted_pdf and os.path.exists(highlighted_pdf):
                    with open(highlighted_pdf, 'rb') as doc:
                        await context.bot.send_document(chat_id=chat_id, document=doc,
                            caption=f"PDF com '{result['keyword']}' destacado")
                
                total_sent += 1
                
            except Exception as e:
                logger.error(f"Error sending result to {chat_id}: {e}")
        
        try:
            await context.bot.send_message(chat_id=chat_id, text=f"✅ Pesquisa automática concluída! {len(user_result_list)} novos resultados encontrados.")
        except Exception as e:
            logger.error(f"Failed to send completion message to {chat_id}: {e}")
    
    cleanup_temp()
    logger.info(f"Scheduled check finished. Total notifications sent: {total_sent}")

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
    application.add_handler(CommandHandler("listar", listar))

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
