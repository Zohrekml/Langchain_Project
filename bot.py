from langchain_openai import ChatOpenAI
from langchain.tools import tool
from langchain_core.messages import SystemMessage
from dotenv import load_dotenv
import smtplib
from email.mime.text import MIMEText
import os
import gspread
from google.oauth2.service_account import Credentials
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

load_dotenv()

EMAIL = os.getenv("EMAIL_ADDRESS")
PASSWORD = os.getenv("EMAIL_PASSWORD")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")



@tool
def send_email(to: str, subject: str, body: str):
    """Send Email"""
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = EMAIL
    msg["To"] = to

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL, PASSWORD)
            server.sendmail(EMAIL, to, msg.as_string())
        return f"Email sent successfully"
    except Exception as e:
        return f"Error:{e}"
    


@tool
def write_to_sheet(data:list):
    """Write to Sheet"""
    SERVICE_ACCOUNT_FILE = "test.json"
    SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
    try:
        creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        gc = gspread.authorize(creds)
        SPREADSHEET_ID = "194L0F4R8e44Ms4do6chzxzdXcnjhuRMoj12BYicRGyE"
        sheet = gc.open_by_key(SPREADSHEET_ID).sheet1
        sheet.append_row(data)
        return "Write to sheet successfully"
    except Exception as e:
        return f"Error:{e}"


llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url="https://api.metisai.ir/openai/v1")

llm_with_tools = llm.bind_tools([send_email,write_to_sheet])

system = SystemMessage(
    content=("You are an AI assistant that can send emails using the 'send_email' tool. "
        "and write rows to google sheet using the 'write_to_sheet' tool"
        "When the user asks you to send an email, call 'send_email' tool with arguments: to, subject, and body. "
        "When the user asks you to write to sheet , call 'write_to_sheet' tool "))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hello , How can I help you?")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    response = llm_with_tools.invoke([system, ("user", user_message)])

    # Handle tool calls if any
    if hasattr(response, "tool_calls") and response.tool_calls:
        for call in response.tool_calls:
            tool_name = call["name"]
            args = call["args"]
            if tool_name == "send_email":
                result = send_email.invoke(args)
                await update.message.reply_text(result)
            elif tool_name == "write_to_sheet":
                result = write_to_sheet.invoke(args)
                await update.message.reply_text(result)
    await update.message.reply_text(response.content)

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
app.run_polling()