from datetime import datetime, date, timedelta
from typing import Dict, Any, List
import database

# Limite di legge (D.Lgs. 184/2023): massimo 10 mesi per annualità assicurativa
MAX_SUSPENSION_MONTHS = 10
MAX_SUSPENSION_DAYS = 304  # 10 mesi standard (circa 304-305 giorni)
MIN_SUSPENSION_DAYS_GENERALI = 30  # Minimo 30 giorni per avere la proroga della polizza
NOTICE_DAYS_GENERALI = 10  # Preavviso minimo previsto per legge/compagnia

def format_date(d: date) -> str:
    return d.strftime("%d/%m/%Y")

def parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()

def make_progress_bar(used: int, total: int, length: int = 10) -> str:
    percent = min(1.0, max(0.0, used / total)) if total > 0 else 0
    filled = int(round(length * percent))
    bar = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {used}/{total} gg ({percent*100:.1f}%)"

def get_bike_status_summary(bike_id: int, today: date = None) -> Dict[str, Any]:
    if today is None:
        today = date.today()

    bike = database.get_bike(bike_id)
    if not bike:
        return {}

    policy_start = parse_date(bike['policy_start'])
    original_expiry = parse_date(bike['original_expiry'])
    current_expiry = parse_date(bike['current_expiry'])
    is_suspended = bool(bike['is_suspended'])
    
    past_suspensions = database.get_suspensions(bike_id)
    suspended_days_past = sum(s['duration_days'] for s in past_suspensions)

    current_susp_days = 0
    if is_suspended and bike['current_suspension_start']:
        susp_start = parse_date(bike['current_suspension_start'])
        if today >= susp_start:
            current_susp_days = (today - susp_start).days

    total_suspended_days = suspended_days_past + current_susp_days
    remaining_suspendable_days = max(0, MAX_SUSPENSION_DAYS - total_suspended_days)

    # Giorni attivi rimanenti di polizza prima della scadenza
    if is_suspended:
        active_days_remaining = (current_expiry - parse_date(bike['current_suspension_start'])).days
    else:
        active_days_remaining = max(0, (current_expiry - today).days)

    return {
        "id": bike['id'],
        "name": bike['name'],
        "owner": bike['owner'],
        "policy_start": policy_start,
        "original_expiry": original_expiry,
        "current_expiry": current_expiry,
        "is_suspended": is_suspended,
        "current_suspension_start": parse_date(bike['current_suspension_start']) if bike['current_suspension_start'] else None,
        "past_suspensions": past_suspensions,
        "suspended_days_total": total_suspended_days,
        "remaining_suspendable_days": remaining_suspendable_days,
        "active_days_remaining": active_days_remaining,
        "is_near_max_limit": total_suspended_days >= (MAX_SUSPENSION_DAYS - 30),
        "has_reached_max_limit": total_suspended_days >= MAX_SUSPENSION_DAYS
    }

def calculate_optimal_plan(today: date = None) -> Dict[str, Any]:
    if today is None:
        today = date.today()

    # Leggi preferenza inverno salvata (es. '11-20' e '03-10')
    w_start_str = database.get_setting("winter_start", "11-20")
    w_end_str = database.get_setting("winter_end", "03-10")

    w_start_m, w_start_d = map(int, w_start_str.split("-"))
    w_end_m, w_end_d = map(int, w_end_str.split("-"))

    # Calcola il prossimo periodo invernale
    # Se siamo già dopo la fine dell'inverno (dopo marzo) o in autunno, il target è l'inverno corrente/prossimo
    winter_start_year = today.year if today.month >= w_end_m else today.year - 1
    target_winter_start = date(winter_start_year, w_start_m, w_start_d)
    target_winter_end = date(winter_start_year + 1, w_end_m, w_end_d)

    # Se target_winter_end è già passato rispetto ad oggi, sposta all'anno dopo
    if target_winter_end < today:
        winter_start_year += 1
        target_winter_start = date(winter_start_year, w_start_m, w_start_d)
        target_winter_end = date(winter_start_year + 1, w_end_m, w_end_d)

    bikes_summary = [get_bike_status_summary(1, today), get_bike_status_summary(2, today)]
    recommendations = []

    for summary in bikes_summary:
        b_name = f"{summary['name']} ({summary['owner']})"
        rem_stop = summary['remaining_suspendable_days']
        curr_exp = summary['current_expiry']

        # Durata ideale dello stop invernale pianificato
        ideal_stop_days = (target_winter_end - target_winter_start).days
        
        # Non possiamo superare i giorni di stop residui per legge
        actual_stop_days = min(ideal_stop_days, rem_stop)
        
        # La nuova data di fine stop effettiva
        actual_winter_end = target_winter_start + timedelta(days=actual_stop_days)
        
        # Nuova scadenza proiettata dopo lo stop
        projected_new_expiry = curr_exp + timedelta(days=actual_stop_days)

        # Preavviso di legge (10 giorni prima)
        notice_date = target_winter_start - timedelta(days=NOTICE_DAYS_GENERALI)

        rec = {
            "bike_id": summary['id'],
            "name": b_name,
            "target_stop_start": target_winter_start,
            "target_stop_end": actual_winter_end,
            "stop_days_planned": actual_stop_days,
            "notice_date": notice_date,
            "current_expiry": curr_exp,
            "projected_expiry": projected_new_expiry,
            "stop_days_left_after": rem_stop - actual_stop_days,
            "is_truncated_by_law": actual_stop_days < ideal_stop_days
        }
        recommendations.append(rec)

    return {
        "winter_start_pref": f"{w_start_d:02d}/{w_start_m:02d}",
        "winter_end_pref": f"{w_end_d:02d}/{w_end_m:02d}",
        "target_winter_start": target_winter_start,
        "target_winter_end": target_winter_end,
        "recommendations": recommendations,
        "bikes_summary": bikes_summary
    }

def generate_report_text(today: date = None) -> str:
    if today is None:
        today = date.today()

    plan = calculate_optimal_plan(today)
    lines = []
    lines.append("🏍️ *PIANO OTTIMIZZAZIONE ASSICURAZIONE MOTO*")
    lines.append(f"📅 Data odierna: {format_date(today)}")
    lines.append("⚖️ _Regola D.Lgs. 184/2023: Max 10 mesi (304 gg) di stop totale per polizza_")
    lines.append("🛡️ _Regola Generali: Minimo 30 gg per proroga, preavviso 10 gg_\n")

    for s in plan['bikes_summary']:
        status_ico = "⏸️ SOSPESA" if s['is_suspended'] else "🟢 ATTIVA"
        lines.append(f"*{s['name']}* ({s['owner']}) — {status_ico}")
        lines.append(f"• Inizio annualità: `{format_date(s['policy_start'])}`")
        lines.append(f"• Scadenza attuale: `{format_date(s['current_expiry'])}`")
        lines.append(f"• Giorni attivi rimasti: *{s['active_days_remaining']} gg*")
        lines.append(f"• Stop consumato: {make_progress_bar(s['suspended_days_total'], MAX_SUSPENSION_DAYS)}")
        lines.append(f"• Stop residuo legale: *{s['remaining_suspendable_days']} gg* (~{s['remaining_suspendable_days']//30} mesi)")
        lines.append("")

    lines.append("━━━━━━━━━━━━━━━━━━━━━")
    lines.append("🎯 *PERIODO OTTIMALE CONSIGLIATO PER ENTRAMBE*")
    lines.append(f"❄️ _Finestra freddo preferita: {plan['winter_start_pref']} ➔ {plan['winter_end_pref']}_\n")

    for rec in plan['recommendations']:
        lines.append(f"👉 *{rec['name']}*:")
        lines.append(f"  📝 *Invia comunicazione a Generali entro:* `{format_date(rec['notice_date'])}` (preavviso 10 gg)")
        lines.append(f"  ⏸️ *Data inizio stop:* `{format_date(rec['target_stop_start'])}`")
        lines.append(f"  ▶️ *Data riavvio:* `{format_date(rec['target_stop_end'])}` ({rec['stop_days_planned']} giorni di stop)")
        lines.append(f"  🚀 *Nuova Scadenza Polizza:* *{format_date(rec['projected_expiry'])}* (guadagni +{rec['stop_days_planned']} gg)")
        lines.append(f"  📊 Stop ancora sfruttabile in futuro: *{rec['stop_days_left_after']} gg*")
        if rec['is_truncated_by_law']:
            lines.append("  ⚠️ _Attenzione: stop ridotto per non sforare i 10 mesi di legge!_")
        lines.append("")

    lines.append("💡 *Vantaggio per voi:*")
    lines.append("Entrambe le moto resteranno coperte durante tutta la primavera e l'estate, massimizzando i mesi di guida insieme!")

    return "\n".join(lines)
