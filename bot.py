import os, asyncio, logging
from dotenv import load_dotenv
load_dotenv()
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from telegram import Update
import core
from sentiment import classify
logging.basicConfig(level=logging.WARNING)
logging.getLogger("httpx").setLevel(logging.CRITICAL)
def ids(name): return {int(x.strip()) for x in os.getenv(name,"").split(",") if x.strip()}
GROUPS=ids("ALLOWED_GROUPS")
ADMINS=ids("ADMIN_IDS")
NOTICE=("Analytics is opt-in. /optin allows collection of message timestamps, explicit reply IDs and estimated tone. "
        "Text is not stored; if enabled, a local AI can process it. Reports are restricted to the dashboard operator. "
        "/optout deletes your stored records. /privacy repeats this notice.")
def allowed(u):
    return bool(u.effective_chat and u.effective_chat.type in ("group","supergroup") and u.effective_chat.id in GROUPS)
async def admin(u,c):
    if not allowed(u) or not u.effective_user or u.effective_user.id not in ADMINS: return False
    member=await c.bot.get_chat_member(u.effective_chat.id,u.effective_user.id)
    return member.status in ("administrator","creator")
async def start(u,c):
    if await admin(u,c):
        core.enable(u.effective_chat.id,True)
        await u.effective_message.reply_text(NOTICE)
async def stop(u,c):
    if await admin(u,c):
        core.enable(u.effective_chat.id,False)
        await u.effective_message.reply_text("Analytics disabled and stored group records deleted.")
async def optin(u,c):
    if allowed(u) and u.effective_user and not u.effective_user.is_bot:
        ok=core.consent(u.effective_chat.id,u.effective_user.id,True)
        await u.effective_message.reply_text("Opted in. "+NOTICE if ok else "Analytics is not enabled.")
async def optout(u,c):
    if allowed(u) and u.effective_user:
        core.consent(u.effective_chat.id,u.effective_user.id,False)
        await u.effective_message.reply_text("Opted out; your stored messages were deleted.")
async def privacy(u,c):
    if allowed(u): await u.effective_message.reply_text(NOTICE)
async def collect(u,c):
    if not allowed(u) or not u.message or not u.effective_user or u.effective_user.is_bot or u.message.sender_chat: return
    m=u.message; g=u.effective_chat.id; user=u.effective_user.id
    if not core.permitted(g,user): return
    tone=await asyncio.to_thread(classify,m.text or m.caption or "")
    core.record(g,m.message_id,user,int(m.date.timestamp()),m.reply_to_message.message_id if m.reply_to_message else None,tone)
async def error(u,c):
    logging.warning("Bot handler error: %s",type(c.error).__name__)
def main():
    token=os.getenv("BOT_TOKEN")
    if not token or not GROUPS or not ADMINS: raise SystemExit("Configure BOT_TOKEN, ALLOWED_GROUPS and ADMIN_IDS in .env")
    app=Application.builder().token(token).build()
    for command,fn in [("analytics_on",start),("analytics_off",stop),("optin",optin),("optout",optout),("privacy",privacy)]:
        app.add_handler(CommandHandler(command,fn))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.COMMAND,collect))
    app.add_error_handler(error)
    app.run_polling(allowed_updates=[Update.MESSAGE],drop_pending_updates=True)
if __name__=="__main__": main()
