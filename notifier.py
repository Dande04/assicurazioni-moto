import os
import sys
import json
import urllib.request
import urllib.parse
from datetime import date, datetime, timedelta
import optimizer
import database

# Configurazione (modificabile da variabili d'ambiente o file)
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "moto_assicurazione_andre")
NOTIFICATION_EMAIL = os.getenv("NOTIFICATION_EMAIL", "andreamarcucci23@gmail.com")
APP_URL = os.getenv("APP_URL", "https://cheddar-echium-8fj6j.ship.place/")

def send_email_formsubmit(email: str, title: str, message: str):
    if not email:
        return False
    try:
        url = f"https://formsubmit.co/ajax/{urllib.parse.quote(email)}"
        payload = {
            "name": "Bot Assicurazione Moto",
            "_subject": title,
            "_template": "box",
            "_captcha": "false",
            "messaggio": message,
            "link_sito": APP_URL
        }
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Referer": APP_URL
            },
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=10) as res:
            res_json = json.loads(res.read().decode('utf-8'))
            print(f"[✔] Email inviata con successo via FormSubmit a {email} (Mittente: Bot Assicurazione Moto): {res_json}")
            return True
    except Exception as e:
        print(f"[⚠️] Invio email non riuscito: {e}", file=sys.stderr)
        return False

def send_notification(title: str, message: str, email: str = "", tags: str = "motorcycle,warning", priority: str = "high"):
    url = f"https://ntfy.sh/{NTFY_TOPIC}"
    
    # Formatta il messaggio con il link per accedere direttamente al sito
    full_message = (
        f"{message}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📱 CLICCA QUI PER APRIRE IL SITO E INSERIRE LE NUOVE DATE:\n"
        f"{APP_URL}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━"
    )

    headers = {
        "Title": title.encode('utf-8'),
        "Priority": priority,
        "Tags": tags,
        # Permette a ntfy di aprire direttamente il sito con 1 tocco sul telefono
        "Click": APP_URL,
        "Actions": f"view, 📱 Apri Sito e Inserisci Date, {APP_URL}"
    }

    data = full_message.encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')

    # 1. Notifica Push via ntfy
    try:
        with urllib.request.urlopen(req) as response:
            res_body = response.read().decode('utf-8')
            print(f"[✔] Notifica Push inviata a ntfy.sh/{NTFY_TOPIC}!")
    except Exception as e:
        print(f"[❌] Errore invio push: {e}", file=sys.stderr)

    # 2. Email su Gmail via FormSubmit
    target_email = email if email else NOTIFICATION_EMAIL
    if target_email:
        send_email_formsubmit(target_email, title, message)

    return True, "Notifica elaborata"

def check_and_notify_daily(today: date = None):
    if today is None:
        today = date.today()

    database.init_db()
    plan = optimizer.calculate_optimal_plan(today)
    alerts_triggered = []

    # Cadenza delle notifiche richieste: 14gg (2 sett), 7gg (1 sett), 3gg, 1gg e 0gg (IL GIORNO STESSO)
    countdown_steps = [14, 7, 3, 1, 0]

    # Controlla SEPARATAMENTE sia la moto di Andre (KTM) sia quella del Babbo (Yamaha)
    for rec in plan['recommendations']:
        name = rec['name']                     # Es. "KTM (Tuo)" oppure "Yamaha (Tuo Babbo)"
        stop_start = rec['target_stop_start']  # Data inizio stop effettivo
        stop_end = rec['target_stop_end']      # Data prevista riattivazione primaverile

        # ========================================================
        # 1. NOTIFICHE STOP INVERNALE (14gg, 7gg, 3gg, 1gg, 0gg)
        # ========================================================
        days_to_stop = (stop_start - today).days
        if days_to_stop in countdown_steps:
            if days_to_stop == 0:
                title = f"🛑 OGGI SI FERMA LA MOTO: {name}"
                msg = (
                    f"Da oggi la moto {name} va SOSPESA per l'inverno ({optimizer.format_date(stop_start)})!\n"
                    f"I tuoi giorni pagati sono congelati e la scadenza finale slitta di +{rec['stop_days_planned']} giorni in avanti."
                )
                priority = "urgent"
                tags = "snowflake,warning"
            elif days_to_stop == 1:
                title = f"⏰ DOMANI: Stop Assicurazione per {name}"
                msg = f"Domani è il giorno in cui fermare l'assicurazione di {name} per l'inverno ({optimizer.format_date(stop_start)})!"
                priority = "high"
                tags = "alarm_clock,motorcycle"
            elif days_to_stop == 3:
                title = f"⏳ Tra 3 giorni: Stop Assicurazione per {name}"
                msg = f"Promemoria: il {optimizer.format_date(stop_start)} è previsto il fermo assicurativo per {name}."
                priority = "high"
                tags = "calendar,motorcycle"
            elif days_to_stop == 7:
                title = f"📅 Tra 1 settimana: Stop Assicurazione per {name}"
                msg = f"Manca 1 settimana allo stop invernale di {name} ({optimizer.format_date(stop_start)})."
                priority = "default"
                tags = "calendar,motorcycle"
            elif days_to_stop == 14:
                title = f"🗓️ Tra 2 settimane: Stop Assicurazione per {name}"
                msg = f"Promemoria anticipato: il {optimizer.format_date(stop_start)} è in programma il fermo invernale per {name}."
                priority = "default"
                tags = "motorcycle"

            send_notification(title, msg, tags=tags, priority=priority)
            alerts_triggered.append(title)

        # ========================================================
        # 2. NOTIFICHE RIATTIVAZIONE PRIMAVERILE (14gg, 7gg, 3gg, 1gg, 0gg)
        # ========================================================
        days_to_restart = (stop_end - today).days
        if days_to_restart in countdown_steps:
            if days_to_restart == 0:
                title = f"🎉 OGGI È IL GIORNO! SI RIATTIVA {name}"
                msg = (
                    f"Oggi è la data programmata per rimettere su strada {name}!\n"
                    f"👉 Se la riattivi oggi, la nuova scadenza estesa diventa: {optimizer.format_date(rec['projected_expiry'])}!\n"
                    f"👉 Se invece quel giorno piove o non puoi riattivarla oggi, tocca il link sotto per inserire la data reale: il sito ti ricalcola tutto all'istante!"
                )
                priority = "urgent"
                tags = "tada,rocket,motorcycle"
            elif days_to_restart == 1:
                title = f"⏰ DOMANI SI RIATTIVA: {name}"
                msg = f"Domani è in programma la riattivazione di {name} su strada! Controlla pressione gomme e batteria."
                priority = "high"
                tags = "wrench,motorcycle"
            elif days_to_restart == 3:
                title = f"⏳ Tra 3 giorni si riattiva {name}"
                msg = f"Mancano solo 3 giorni al riavvio su strada di {name} ({optimizer.format_date(stop_end)})!"
                priority = "default"
                tags = "sunny,motorcycle"
            elif days_to_restart == 7:
                title = f"📅 Tra 1 settimana si riattiva {name}"
                msg = f"Tra 7 giorni si riparte! Preparati per la bella stagione su {name}."
                priority = "default"
                tags = "calendar,motorcycle"
            elif days_to_restart == 14:
                title = f"🌤️ Tra 2 settimane si riapre la stagione per {name}"
                msg = f"Mancano 14 giorni alla data stimata di riavvio ({optimizer.format_date(stop_end)}) per {name}."
                priority = "default"
                tags = "motorcycle"

            send_notification(title, msg, tags=tags, priority=priority)
            alerts_triggered.append(title)

    if not alerts_triggered:
        print(f"[*] Controllo eseguito per oggi ({optimizer.format_date(today)}): nessuna notifica di countdown in scadenza.")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        email_arg = sys.argv[2] if len(sys.argv) > 2 else ""
        print("[*] Invio notifica di test con link diretto...")
        send_notification(
            "🏍️ Test Notifica con Link Diretto",
            "Questa è una notifica di prova! Noterai che sia sul telefono (ntfy) che nell'email c'è il pulsante/link diretto per aprire il sito e aggiornare le date in qualsiasi momento.",
            email=email_arg
        )
    else:
        check_and_notify_daily()
