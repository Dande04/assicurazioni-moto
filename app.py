import os
import json
from datetime import datetime, date
from flask import Flask, render_template, request, jsonify

import database
import optimizer

app = Flask(__name__, template_folder="templates", static_folder="static")

# Inizializza database con i dati di KTM e Yamaha
database.init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/status", methods=["GET"])
def get_status():
    today = date.today()
    bikes = [database.get_bike(1), database.get_bike(2)]
    data = []

    for b in bikes:
        summary = optimizer.get_bike_status_summary(b['id'], today)
        past_list = []
        for p in summary['past_suspensions']:
            past_list.append({
                "start": p['start_date'],
                "end": p['end_date'],
                "days": p['duration_days'],
                "note": p['note']
            })

        data.append({
            "id": summary['id'],
            "name": summary['name'],
            "owner": summary['owner'],
            "is_suspended": summary['is_suspended'],
            "policy_start": summary['policy_start'].strftime("%d/%m/%Y"),
            "original_expiry": summary['original_expiry'].strftime("%d/%m/%Y"),
            "current_expiry": summary['current_expiry'].strftime("%d/%m/%Y"),
            "active_days_remaining": summary['active_days_remaining'],
            "suspended_days_total": summary['suspended_days_total'],
            "max_suspension_days": optimizer.MAX_SUSPENSION_DAYS,
            "remaining_suspendable_days": summary['remaining_suspendable_days'],
            "used_percentage": round((summary['suspended_days_total'] / optimizer.MAX_SUSPENSION_DAYS) * 100, 1),
            "past_suspensions": past_list
        })

    return jsonify({"bikes": data, "today": today.strftime("%d/%m/%Y")})

@app.route("/api/optimize", methods=["GET"])
def get_optimization():
    today = date.today()
    plan = optimizer.calculate_optimal_plan(today)
    
    recs = []
    for r in plan['recommendations']:
        recs.append({
            "bike_id": r['bike_id'],
            "name": r['name'],
            "target_stop_start": r['target_stop_start'].strftime("%d/%m/%Y"),
            "target_stop_end": r['target_stop_end'].strftime("%d/%m/%Y"),
            "notice_date": r['notice_date'].strftime("%d/%m/%Y"),
            "stop_days_planned": r['stop_days_planned'],
            "current_expiry": r['current_expiry'].strftime("%d/%m/%Y"),
            "projected_expiry": r['projected_expiry'].strftime("%d/%m/%Y"),
            "stop_days_left_after": r['stop_days_left_after'],
            "is_truncated": r['is_truncated_by_law']
        })

    return jsonify({
        "winter_start_pref": plan['winter_start_pref'],
        "winter_end_pref": plan['winter_end_pref'],
        "recommendations": recs
    })

@app.route("/api/suspend", methods=["POST"])
def suspend_bike():
    data = request.json or {}
    bike_id = int(data.get("bike_id", 0))
    start_date = data.get("start_date", date.today().strftime("%Y-%m-%d"))

    bike = database.get_bike(bike_id)
    if not bike:
        return jsonify({"success": False, "message": "Moto non trovata"}), 404

    if bike['is_suspended']:
        return jsonify({"success": False, "message": f"La moto {bike['name']} è già sospesa!"}), 400

    database.suspend_bike(bike_id, start_date)
    return jsonify({"success": True, "message": f"{bike['name']} impostata come sospesa dal {start_date}"})

@app.route("/api/reactivate", methods=["POST"])
def reactivate_bike():
    data = request.json or {}
    bike_id = int(data.get("bike_id", 0))
    end_date = data.get("end_date", date.today().strftime("%Y-%m-%d"))

    new_expiry, msg = database.reactivate_bike(bike_id, end_date)
    if not new_expiry:
        return jsonify({"success": False, "message": msg}), 400

    return jsonify({"success": True, "message": msg, "new_expiry": new_expiry.strftime("%d/%m/%Y")})

@app.route("/api/settings", methods=["POST"])
def update_settings():
    data = request.json or {}
    w_start = data.get("winter_start")
    w_end = data.get("winter_end")

    if w_start and w_end:
        database.set_setting("winter_start", w_start)
        database.set_setting("winter_end", w_end)
        return jsonify({"success": True, "message": "Finestra invernale aggiornata!"})

    return jsonify({"success": False, "message": "Parametri non validi"}), 400

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
