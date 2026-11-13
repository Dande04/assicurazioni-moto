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

    bikes_summary = [get_bike_status_summary(1, today), get_bike_status_summary(2, today)]
    recommendations = []

    # Configurazione indipendente e ottimizzata per ciascuna moto:
    # KTM: scadenza ravvicinata (17/12/2026), conviene fermarla a inizio/metà nov (10/11) e riavviarla il 10/04/2027
    # Yamaha: scadenza lontana (01/07/2027, 247 gg attivi), babbo può girare più a lungo a nov (20/11) e riattivare presto (15/03/2027)
    custom_bike_windows = {
        1: (date(2026, 11, 10), date(2027, 4, 10)),
        2: (date(2026, 11, 20), date(2027, 3, 15))
    }

    for summary in bikes_summary:
        b_id = summary['id']
        b_name = f"{summary['name']} ({summary['owner']})"
        rem_stop = summary['remaining_suspendable_days']
        curr_exp = summary['current_expiry']

        target_start, target_end = custom_bike_windows.get(b_id, (date(2026, 11, 10), date(2027, 4, 10)))

        # Durata ideale dello stop invernale pianificato
        ideal_stop_days = (target_end - target_start).days
        
        # Non possiamo superare i giorni di stop residui per legge
        actual_stop_days = min(ideal_stop_days, rem_stop)
        
        # La nuova data di fine stop effettiva
        actual_winter_end = target_start + timedelta(days=actual_stop_days)
        
        # Nuova scadenza proiettata dopo lo stop
        projected_new_expiry = curr_exp + timedelta(days=actual_stop_days)

        rec = {
            "bike_id": b_id,
            "name": b_name,
            "target_stop_start": target_start,
            "target_stop_end": actual_winter_end,
            "stop_days_planned": actual_stop_days,
            "current_expiry": curr_exp,
            "projected_expiry": projected_new_expiry,
            "stop_days_left_after": rem_stop - actual_stop_days,
            "is_truncated_by_law": actual_stop_days < ideal_stop_days
        }
        recommendations.append(rec)

    return {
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
    lines.append("🛡️ _Regola Generali: Minimo 30 gg continuativi per proroga della scadenza_\n")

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
    lines.append("🎯 *DATE STOP E RIAVVIO OTTIMIZZATE (INDIPENDENTI)*\n")

    for rec in plan['recommendations']:
        lines.append(f"👉 *{rec['name']}*:")
        lines.append(f"  🛑 *Data Stop Assicurazione:* `{format_date(rec['target_stop_start'])}`")
        lines.append(f"  🚀 *Data Riattivazione Primavera:* `{format_date(rec['target_stop_end'])}` ({rec['stop_days_planned']} giorni di stop)")
        lines.append(f"  📅 *Nuova Scadenza Prorogata:* *{format_date(rec['projected_expiry'])}* (+{rec['stop_days_planned']} gg)")
        lines.append(f"  📊 Stop ancora sfruttabile in futuro: *{rec['stop_days_left_after']} gg*")
        if rec['is_truncated_by_law']:
            lines.append("  ⚠️ _Attenzione: stop ridotto per non sforare i 10 mesi di legge!_")
        lines.append("")

    lines.append("💡 *Vantaggio per voi:*")
    lines.append("Entrambe le moto resteranno coperte durante tutta la primavera e l'estate, massimizzando i mesi di guida insieme!")

    return "\n".join(lines)
