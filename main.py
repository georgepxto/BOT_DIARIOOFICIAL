import os
import logging
import shutil
from datetime import time, timezone, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

import config
from scraper import search_all_keywords, search_diario
from pdf_processor import process_result
from subscription_manager import add_subscriber, get_subscribers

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
    
    logger.info(f"User {user_first_name} ({chat_id}) started the bot.")
    
    if add_subscriber(chat_id):
        keywords_list = "\n".join([f"• {kw}" for kw in config.get_keywords()])
        await update.message.reply_text(
            f"Olá, {user_first_name}! 👋\n\n"
            f"Você foi inscrito para receber notificações do *Diário Oficial do Piauí*.\n\n"
            f"📋 *Palavras-chave monitoradas:*\n{keywords_list}\n\n"
            f"🛠️ *Comandos disponíveis:*\n"
            f"/help - Mostrar ajuda completa\n"
            f"/buscar - Busca manual\n"
            f"/pesquisar - Pesquisar termo específico\n"
            f"/adicionar - Adicionar palavra-chave\n"
            f"/remover - Remover palavra-chave\n"
            f"/listar - Listar palavras-chave\n\n"
            f"⏰ Pesquisa automática: *12:00 (Brasília)*",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            f"Olá, {user_first_name}! Você já está inscrito. ✅\n\n"
            f"Digite /help para ver os comandos disponíveis."
        )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /help command - show all available commands."""
    keywords_count = len(config.get_keywords())
    
    help_text = (
        "🤖 *Bot do Diário Oficial do Piauí*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "📝 *COMANDOS DE BUSCA:*\n\n"
        "🔹 /buscar\n"
        "   Realiza busca manual com todas as palavras-chave cadastradas.\n\n"
        "🔹 /pesquisar <termo>\n"
        "   Pesquisa um termo específico (não precisa estar cadastrado).\n"
        "   _Exemplo: /pesquisar Prefeitura de Teresina_\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚙️ *GERENCIAR PALAVRAS-CHAVE:*\n\n"
        "🔹 /adicionar <termo>\n"
        "   Adiciona uma palavra-chave permanente às buscas.\n"
        "   _Exemplo: /adicionar Minha Empresa LTDA_\n\n"
        "🔹 /remover <termo>\n"
        "   Remove uma palavra-chave da lista.\n"
        "   _Exemplo: /remover Minha Empresa LTDA_\n\n"
        "🔹 /listar\n"
        "   Lista todas as palavras-chave cadastradas.\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "ℹ️ *INFORMAÇÕES:*\n\n"
        "🔹 /start - Iniciar/reiniciar o bot\n"
        "🔹 /help - Mostrar esta ajuda\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 *Status:* {keywords_count} palavras-chave cadastradas\n"
        "⏰ *Pesquisa automática:* Diária às 12:00 (Brasília)"
    )
    
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /buscar command - triggers immediate search."""
    chat_id = update.effective_chat.id
    keywords = config.get_keywords()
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
    """Handler for /adicionar <termo> command - add a permanent keyword."""
    if not context.args:
        await update.message.reply_text(
            "❌ Por favor, forneça um termo para adicionar.\n"
            "Exemplo: `/adicionar Minha Empresa`",
            parse_mode='Markdown'
        )
        return
    
    keyword = " ".join(context.args)
    
    if config.add_keyword(keyword):
        keywords_list = "\n".join([f"• {kw}" for kw in config.get_keywords()])
        await update.message.reply_text(
            f"✅ Palavra-chave *{keyword}* adicionada com sucesso!\n\n"
            f"📋 Lista atualizada:\n{keywords_list}",
            parse_mode='Markdown'
        )
        logger.info(f"Keyword added: {keyword}")
    else:
        await update.message.reply_text(
            f"⚠️ A palavra-chave *{keyword}* já existe na lista.",
            parse_mode='Markdown'
        )

async def remover(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /remover <termo> command - remove a keyword."""
    if not context.args:
        await update.message.reply_text(
            "❌ Por favor, forneça um termo para remover.\n"
            "Exemplo: `/remover Minha Empresa`",
            parse_mode='Markdown'
        )
        return
    
    keyword = " ".join(context.args)
    
    if config.remove_keyword(keyword):
        keywords_list = "\n".join([f"• {kw}" for kw in config.get_keywords()])
        await update.message.reply_text(
            f"✅ Palavra-chave *{keyword}* removida com sucesso!\n\n"
            f"📋 Lista atualizada:\n{keywords_list}",
            parse_mode='Markdown'
        )
        logger.info(f"Keyword removed: {keyword}")
    else:
        await update.message.reply_text(
            f"❌ A palavra-chave *{keyword}* não foi encontrada na lista.",
            parse_mode='Markdown'
        )

async def listar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /listar command - list all keywords."""
    keywords = config.get_keywords()
    
    if keywords:
        keywords_list = "\n".join([f"{i+1}. {kw}" for i, kw in enumerate(keywords)])
        await update.message.reply_text(
            f"📋 *Palavras-chave monitoradas ({len(keywords)}):*\n\n{keywords_list}",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            "⚠️ Nenhuma palavra-chave cadastrada.\n"
            "Use /adicionar <termo> para adicionar."
        )

async def check_updates(context: ContextTypes.DEFAULT_TYPE):
    """Scheduled job to check for new publications."""
    logger.info("Starting scheduled check...")
    
    subscribers = get_subscribers()
    if not subscribers:
        logger.info("No subscribers yet. Skipping check.")
        return
    
    # Notify subscribers that search is starting
    for chat_id in subscribers:
        try:
            await context.bot.send_message(chat_id=chat_id, text="🔍 Iniciando pesquisa automática...")
        except Exception as e:
            logger.error(f"Failed to send start message to {chat_id}: {e}")
    
    # Ensure temp directory exists
    os.makedirs(config.TEMP_DIR, exist_ok=True)
    
    history = load_history()
    keywords = config.get_keywords()
    results = search_all_keywords(keywords)
    
    new_results = []
    for result in results:
        # Create unique key for this result
        key = f"{result['keyword']}_{result['edition']}_{result.get('pdf_path', '')}"
        if key not in history:
            new_results.append(result)
            history.add(key)  # Add to set in memory to prevent duplicates within same search
            save_to_history(key)
    
    if not new_results:
        logger.info("No new results found.")
        # Notify subscribers that no new results were found
        for chat_id in subscribers:
            try:
                await context.bot.send_message(chat_id=chat_id, text="✅ Pesquisa automática concluída. Nenhum novo resultado encontrado.")
            except Exception as e:
                logger.error(f"Failed to send completion message to {chat_id}: {e}")
        return
    
    logger.info(f"Found {len(new_results)} new results to notify.")
    
    for result in new_results:
        try:
            process_result_data = process_result(result, config.TEMP_DIR)
            highlighted_pdf = process_result_data.get('pdf_path')
            pdf_url = process_result_data.get('pdf_url')
            pages = process_result_data.get('pages', [])
            
            # Build message - only include link if download was successful
            msg_lines = [
                "🚨 *Nova publicação encontrada!*",
                "",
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
            
            for chat_id in subscribers:
                try:
                    # Don't use parse_mode to avoid Markdown interpreting underscores in URLs
                    await context.bot.send_message(chat_id=chat_id, text=msg)
                    
                    if highlighted_pdf and os.path.exists(highlighted_pdf):
                        with open(highlighted_pdf, 'rb') as doc:
                            await context.bot.send_document(chat_id=chat_id, document=doc,
                                caption=f"PDF com '{result['keyword']}' destacado")
                except Exception as e:
                    logger.error(f"Failed to send to {chat_id}: {e}")
                    
        except Exception as e:
            logger.error(f"Error processing result: {e}")
    
    cleanup_temp()
    
    # Notify subscribers that search is complete
    for chat_id in subscribers:
        try:
            await context.bot.send_message(chat_id=chat_id, text=f"✅ Pesquisa automática concluída! {len(new_results)} novos resultados enviados.")
        except Exception as e:
            logger.error(f"Failed to send completion message to {chat_id}: {e}")
    
    logger.info("Scheduled check finished.")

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
    logger.info(f"Monitoring keywords: {config.get_keywords()}")
    logger.info("Pesquisa automática agendada para 12:00 (horário de Brasília)")
    application.run_polling()

if __name__ == "__main__":
    main()
