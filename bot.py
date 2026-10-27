import os
import sys
import logging
from datetime import datetime, date, timedelta
from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    MessageHandler,
    filters
)

import database
import optimizer
from health_server import start_health_server

# Carica variabili di ambiente da .env
load_dotenv()

# Logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Inizializza database
database.init_db()

def get_main_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("📊 Stato Moto & Polizze", callback_data="btn_status"),
            InlineKeyboardButton("🎯 Miglior Periodo", callback_data="btn_optimize")
        ],
        [
            InlineKeyboardButton("⏸️ Sospendi una Moto", callback_data="btn_suspend_menu"),
            InlineKeyboardButton("▶️ Riattiva una Moto", callback_data="btn_reactivate_menu")
        ],
        [
            InlineKeyboardButton("⚙️ Mesi Freddi Preferiti", callback_data="btn_settings_winter"),
            InlineKeyboardButton("📜 Legge 10 Mesi & Info", callback_data="btn_rules")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name if update.effective_user else "Centauro"
    text = (
        f"👋 Ciao *{user_name}*!\n\n"
        "Benvenuto nel tuo *Assistente Assicurazione Moto 24/7* 🏍️💨\n\n"
        "Questo bot monitora le polizze del tuo *KTM* e della *Yamaha* di tuo babbo, "
        "e calcola la combinazione migliore di stop e riattivazione per godervi le moto "
        "il più a lungo possibile nella bella stagione, senza mai sforare il limite "
        "di legge dei *10 mesi di stop (D.Lgs. 184/2023)*.\n\n"
        "Scegli un'opzione dal menu qui sotto 👇"
    )
    if update.message:
        await update.message.reply_text(text, reply_markup=get_main_keyboard(), parse_mode="Markdown")
    elif update.callback_query:
        await update.callback_query.message.edit_text(text, reply_markup=get_main_keyboard(), parse_mode="Markdown")

async def status_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    today = date.today()
    bikes = [database.get_bike(1), database.get_bike(2)]
    lines = ["📊 *STATO ATTUALE POLIZZE MOTO*\n"]

    for b in bikes:
        summary = optimizer.get_bike_status_summary(b['id'], today)
        status_ico = "⏸️ *SOSPESA*" if summary['is_suspended'] else "🟢 *ATTIVA*"
        lines.append(f"🏍️ *{summary['name']}* ({summary['owner']}) — {status_ico}")
        lines.append(f"• Inizio annualità: `{optimizer.format_date(summary['policy_start'])}`")
        lines.append(f"• Scadenza prorogata: *{optimizer.format_date(summary['current_expiry'])}*")
        lines.append(f"• Giorni di copertura residui: *{summary['active_days_remaining']} gg*")
        lines.append(f"• Limite Stop Legge (10 mesi = 304 gg):")
        lines.append(f"  {optimizer.make_progress_bar(summary['suspended_days_total'], optimizer.MAX_SUSPENSION_DAYS)}")
        lines.append(f"  └ Stop rimasti: *{summary['remaining_suspendable_days']} gg* (~{summary['remaining_suspendable_days']//30} mesi)")

        past = summary['past_suspensions']
        if past:
            lines.append("• _Storico stop passati:_")
            for p in past:
                lines.append(f"  - Dal {optimizer.format_date(optimizer.parse_date(p['start_date']))} al {optimizer.format_date(optimizer.parse_date(p['end_date']))} ({p['duration_days']} gg)")
        lines.append("")

    keyboard = [
        [InlineKeyboardButton("🎯 Calcola Miglior Periodo", callback_data="btn_optimize")],
        [InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]
    ]
    await query.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def optimize_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    today = date.today()
    report = optimizer.generate_report_text(today)

    keyboard = [
        [InlineKeyboardButton("⚙️ Cambia Mesi Freddi", callback_data="btn_settings_winter")],
        [InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]
    ]
    await query.message.edit_text(report, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def rules_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    text = (
        "📜 *COME FUNZIONA LA SOSPENSIONE (LEGGE & GENERALI)*\n\n"
        "⚖️ *Nuova Legge Europea (D.Lgs. 184/2023):*\n"
        "• La sospensione massima consentita per legge è di *10 mesi complessivi* nell'arco di ciascuna annualità assicurativa.\n"
        "• Se si superano i 10 mesi di stop, la polizza non può più essere prorogata e scade.\n\n"
        "🛡️ *Regole Generali Italia:*\n"
        "• *Durata minima stop:* Solitamente *30 giorni*. Uno stop inferiore a 30 giorni non proroga la scadenza finale.\n"
        "• *Preavviso di comunicazione:* Bisogna comunicare l'intenzione di sospendere con almeno *10 giorni di anticipo* rispetto alla data scelta per il fermo.\n"
        "• *Proroga Scadenza:* Per ogni giorno di sospensione valido, la data di scadenza finale del contratto slitta in avanti di esattamente 1 giorno.\n\n"
        "💡 *Il nostro bot calcola per te:* la combinazione perfetta per fermarle quando fa freddo e farle ripartire cariche per la bella stagione senza perdere nemmeno 1 giorno!"
    )

    keyboard = [[InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]]
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def suspend_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    bikes = [database.get_bike(1), database.get_bike(2)]
    buttons = []
    for b in bikes:
        status_txt = "⏸️ Già sospesa" if b['is_suspended'] else "🟢 Sospendi questa"
        buttons.append([InlineKeyboardButton(f"{b['name']} ({b['owner']}) - {status_txt}", callback_data=f"suspend_bike_{b['id']}")])
    buttons.append([InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")])

    text = (
        "⏸️ *REGISTRA SOSPENSIONE MOTO*\n\n"
        "Quale moto vuoi sospendere?"
    )
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")

async def suspend_bike_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    bike_id = int(query.data.split("_")[-1])
    bike = database.get_bike(bike_id)

    if bike['is_suspended']:
        text = f"⚠️ La moto *{bike['name']}* risulta già sospesa dal `{bike['current_suspension_start']}`!"
        keyboard = [[InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]]
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        return

    # Sospendi con data odierna
    today_str = date.today().strftime("%Y-%m-%d")
    database.suspend_bike(bike_id, today_str)

    text = (
        f"✅ *{bike['name']}* è stata impostata come *SOSPESA* a partire da oggi (`{date.today().strftime('%d/%m/%Y')}`).\n\n"
        "Quando deciderai di riattivarla, userai il tasto 'Riattiva' e la scadenza finale verrà automaticamente prolungata!"
    )
    keyboard = [
        [InlineKeyboardButton("📊 Controlla Stato", callback_data="btn_status")],
        [InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]
    ]
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def reactivate_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    bikes = [database.get_bike(1), database.get_bike(2)]
    buttons = []
    for b in bikes:
        status_txt = "🟢 Già attiva" if not b['is_suspended'] else "▶️ Riattiva questa"
        buttons.append([InlineKeyboardButton(f"{b['name']} ({b['owner']}) - {status_txt}", callback_data=f"reactivate_bike_{b['id']}")])
    buttons.append([InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")])

    text = (
        "▶️ *REGISTRA RIATTIVAZIONE MOTO*\n\n"
        "Quale moto vuoi riattivare?"
    )
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")

async def reactivate_bike_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    bike_id = int(query.data.split("_")[-1])
    bike = database.get_bike(bike_id)

    if not bike['is_suspended']:
        text = f"ℹ️ La moto *{bike['name']}* è già attiva! Non è necessario riattivarla."
        keyboard = [[InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]]
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        return

    today_str = date.today().strftime("%Y-%m-%d")
    new_expiry, msg = database.reactivate_bike(bike_id, today_str)

    text = f"🎉 *{bike['name']} RIATTIVATA!*\n\n{msg}"
    keyboard = [
        [InlineKeyboardButton("📊 Controlla Nuovo Stato", callback_data="btn_status")],
        [InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]
    ]
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def settings_winter_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    curr_start = database.get_setting("winter_start", "11-20")
    curr_end = database.get_setting("winter_end", "03-10")

    text = (
        "⚙️ *CONFIGURAZIONE MESI INVERNALI*\n\n"
        f"Impostazione attuale: *Stop dal {curr_start.split('-')[1]}/{curr_start.split('-')[0]} al {curr_end.split('-')[1]}/{curr_end.split('-')[0]}*\n\n"
        "Scegli una delle finestre di sospensione preferite per il calcolo:"
    )

    keyboard = [
        [InlineKeyboardButton("❄️ 20 Nov ➔ 10 Mar (Standard, ~3.7 mesi)", callback_data="set_winter_11-20_03-10")],
        [InlineKeyboardButton("❄️ 01 Dic ➔ 01 Mar (Breve, ~3 mesi)", callback_data="set_winter_12-01_03-01")],
        [InlineKeyboardButton("❄️ 01 Nov ➔ 31 Mar (Lungo / Freddo, ~5 mesi)", callback_data="set_winter_11-01_03-31")],
        [InlineKeyboardButton("❄️ 15 Nov ➔ 15 Apr (Massima estensione, ~5 mesi)", callback_data="set_winter_11-15_04-15")],
        [InlineKeyboardButton("🔙 Annulla e Torna al Menu", callback_data="btn_main_menu")]
    ]
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def set_winter_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    # Formato: set_winter_MM-DD_MM-DD
    parts = query.data.split("_")
    w_start = parts[2]
    w_end = parts[3]

    database.set_setting("winter_start", w_start)
    database.set_setting("winter_end", w_end)

    text = (
        "✅ *Configurazione Inverno Aggiornata!*\n\n"
        f"Nuova finestra: *Stop dal {w_start.split('-')[1]}/{w_start.split('-')[0]} al {w_end.split('-')[1]}/{w_end.split('-')[0]}*.\n"
        "Tutti i calcoli e le previsioni ottimali sono stati ricalcolati con questa preferenza!"
    )
    keyboard = [
        [InlineKeyboardButton("🎯 Vedi Nuovo Piano Ottimale", callback_data="btn_optimize")],
        [InlineKeyboardButton("🔙 Torna al Menu", callback_data="btn_main_menu")]
    ]
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def reminder_job(context: ContextTypes.DEFAULT_TYPE):
    # Job giornaliero che controlla se mancano 10 giorni alla data di stop consigliata
    today = date.today()
    plan = optimizer.calculate_optimal_plan(today)
    for rec in plan['recommendations']:
        if rec['notice_date'] == today:
            logger.info(f"Oggi è il giorno di preavviso per {rec['name']}!")

def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token or token == "IL_TUO_TELEGRAM_BOT_TOKEN_QUI":
        print("\n" + "="*60)
        print("❌ ERRORE: TELEGRAM_BOT_TOKEN mancante o non configurato!")
        print("1. Crea il bot su Telegram parlando con @BotFather")
        print("2. Inserisci il token nel file .env (TELEGRAM_BOT_TOKEN=...)")
        print("="*60 + "\n")
        sys.exit(1)

    # Avvia health check server per hosting cloud 24/7 (Render, Railway, ecc.)
    start_health_server()

    print("[*] Avvio Bot Telegram Assicurazione Moto in corso...")
    app = ApplicationBuilder().token(token).build()

    # Handlers Comandi
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("menu", start_command))
    app.add_handler(CommandHandler("stato", lambda u, c: status_callback(u, c)))
    app.add_handler(CommandHandler("calcola", lambda u, c: optimize_callback(u, c)))

    # Handlers Pulsanti Callback
    app.add_handler(CallbackQueryHandler(start_command, pattern="^btn_main_menu$"))
    app.add_handler(CallbackQueryHandler(status_callback, pattern="^btn_status$"))
    app.add_handler(CallbackQueryHandler(optimize_callback, pattern="^btn_optimize$"))
    app.add_handler(CallbackQueryHandler(rules_callback, pattern="^btn_rules$"))
    app.add_handler(CallbackQueryHandler(suspend_menu_callback, pattern="^btn_suspend_menu$"))
    app.add_handler(CallbackQueryHandler(suspend_bike_action, pattern="^suspend_bike_"))
    app.add_handler(CallbackQueryHandler(reactivate_menu_callback, pattern="^btn_reactivate_menu$"))
    app.add_handler(CallbackQueryHandler(reactivate_bike_action, pattern="^reactivate_bike_"))
    app.add_handler(CallbackQueryHandler(settings_winter_callback, pattern="^btn_settings_winter$"))
    app.add_handler(CallbackQueryHandler(set_winter_action, pattern="^set_winter_"))

    print("[✔] Bot connesso e in ascolto 24/7!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
