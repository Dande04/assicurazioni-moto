import os
import sys
import json
import urllib.request
import urllib.parse
from datetime import date, datetime, timedelta
import optimizer
import database

NTFY_TOPIC = os.getenv("NTFY_TOPIC", "moto_assicurazione_andre")
NOTIFICATION_EMAIL = os.getenv("NOTIFICATION_EMAIL", "")

def send_notification(title: str, message: str, email: str = "", tags: str = "motorcycle,warning", priority: str = "high"):
    url = f"https://ntfy.sh/{NTFY_TOPIC}"
    headers = {
        "Title": title.encode('utf-8'),
        "Priority": priority,
        "Tags": tags
    }
    
    if email or NOTIFICATION_EMAIL:
        target_email = email if email else NOTIFICATION_EMAIL
        headers["Email"] = target_email

    data = message.encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')

    try:
        with urllib.request.urlopen(req) as response:
            res_body = response.read().decode('utf-8')
            print(f"[✔] Notifica inviata con successo a ntfy.sh/{NTFY_TOPIC}!")
            if email or NOTIFICATION_EMAIL:
                print(f"[✔] Email inviata anche a: {email or NOTIFICATION_EMAIL}")
            return True, res_body
    except Exception as e:
        print(f"[❌] Errore invio notifica: {e}", file=sys.stderr)
        return False, str(e)

def check_and_notify_daily(today: date = None):
    if today is None:
        today = date.today()

    database.init_db()
    plan = optimizer.calculate_optimal_plan(today)
    alerts_triggered = []

    # Cadenza delle notifiche richieste dall'utente:
    # 2 settimane prima (14 gg), 1 settimana prima (7 gg), 3 giorni prima, 1 giorno prima, e il giorno stesso (0 gg)
    countdown_steps = [14, 7, 3, 1, 0]

    for rec in plan['recommendations']:
        name = rec['name']
        notice_date = rec['notice_date']       # Data entro cui inviare preavviso a Generali
        stop_start = rec['target_stop_start']  # Data in cui fermare la moto
        stop_end = rec['target_stop_end']      # Data prevista per la riattivazione

        # 1. NOTIFICHE PER IL PREAVVISO GENERALI
        days_to_notice = (notice_date - today).days
        if days_to_notice in countdown_steps:
            if days_to_notice == 0:
                title = f"🚨 OGGI: PREAVVISO GENERALI ({name})"
                msg = f"Oggi è l'ultimo giorno utile per inviare a Generali la richiesta di stop per {name} dal {optimizer.format_date(stop_start)} (rispetta i 10 gg di legge)!"
                priority = "urgent"
                tags = "rotating_light,warning"
            elif days_to_notice == 1:
                title = f"⏰ DOMANI: Preavviso Generali ({name})"
                msg = f"Domani devi comunicare lo stop di {name} a Generali! Preparati a inviare la richiesta per lo stop del {optimizer.format_date(stop_start)}."
                priority = "high"
                tags = "alarm_clock,warning"
            else:
                title = f"⏳ Mancano {days_to_notice} giorni al Preavviso Generali ({name})"
                msg = f"Promemoria: il {optimizer.format_date(notice_date)} dovrai comunicare a Generali lo stop per {name} previsto per il {optimizer.format_date(stop_start)}."
                priority = "default"
                tags = "calendar,motorcycle"

            send_notification(title, msg, tags=tags, priority=priority)
            alerts_triggered.append(title)

        # 2. NOTIFICHE PER LA RIATTIVAZIONE PRIMAVERILE (O DATA REALE PIANIFICATA)
        days_to_restart = (stop_end - today).days
        if days_to_restart in countdown_steps:
            if days_to_restart == 0:
                title = f"🚀 OGGI SI RIATTIVA: {name}!"
                msg = (
                    f"Oggi è il giorno della riattivazione per {name}!\n"
                    f"Se la riattivi oggi, la nuova scadenza estesa è: {optimizer.format_date(rec['projected_expiry'])}.\n"
                    f"(Se invece la riattivi più tardi, usa lo specchietto sulla Web App per ricalcolare la scadenza esatta!)"
                )
                priority = "urgent"
                tags = "tada,rocket,motorcycle"
            elif days_to_restart == 1:
                title = f"⏰ DOMANI SI RIATTIVA: {name}"
                msg = f"Domani è in programma la riattivazione di {name} su strada! Controlla batteria e gomme."
                priority = "high"
                tags = "wrench,motorcycle"
            elif days_to_restart == 3:
                title = f"⏳ Tra 3 giorni si riattiva {name}"
                msg = f"Promemoria: tra 3 giorni ({optimizer.format_date(stop_end)}) è prevista la riattivazione di {name}!"
                priority = "default"
                tags = "sunny,motorcycle"
            elif days_to_restart == 7:
                title = f"📅 Tra 1 settimana si riattiva {name}"
                msg = f"Tra 7 giorni si riparte! La bella stagione è alle porte. Data riavvio: {optimizer.format_date(stop_end)}."
                priority = "default"
                tags = "calendar,motorcycle"
            elif days_to_restart == 14:
                title = f"🌤️ Tra 2 settimane si riapre la stagione ({name})"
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
        print("[*] Invio notifica di test sequenza...")
        send_notification(
            "🏍️ Test Notifiche Countdown (14gg, 7gg, 3gg, 1gg)",
            "Il sistema di promemoria a 2 settimane, 1 settimana, 3 giorni e 1 giorno prima è attivo e funzionante sia su ntfy che via email!",
            email=email_arg
        )
    else:
        check_and_notify_daily()
