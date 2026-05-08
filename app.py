from flask import Flask, jsonify, request, send_from_directory
import random, time, math, os, webbrowser, threading
from datetime import datetime, timedelta
import uuid

app = Flask(__name__, static_folder='public')

# ─── IN-MEMORY DATA STORE (Singleton Pattern) ───────────────────────────────
class DataStore:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self):
        self.devices = [
            {"id":"d1","name":"Air Conditioner","location":"Living Room","icon":"ac","status":"on","power":1.8,"today":8.2,"extra":"Temp: 22°C","color":"#ef4444"},
            {"id":"d2","name":"LED Lights","location":"Bedroom","icon":"light","status":"on","power":0.08,"today":0.6,"extra":"Bright: 80%","color":"#3b82f6"},
            {"id":"d3","name":"Water Heater","location":"Bathroom","icon":"heater","status":"on","power":0.6,"today":2.4,"extra":"Temp: 55°C","color":"#f59e0b"},
            {"id":"d4","name":"Refrigerator","location":"Kitchen","icon":"fridge","status":"on","power":0.45,"today":4.1,"extra":"Temp: 4°C","color":"#22c55e"},
            {"id":"d5","name":"Washing Machine","location":"Laundry Room","icon":"washer","status":"off","power":0.0,"today":0.0,"extra":"Cycles: 0","color":"#a855f7"},
            {"id":"d6","name":"Smart Plug 1","location":"Home Office","icon":"plug","status":"on","power":0.32,"today":3.1,"extra":"Voltage: 230V","color":"#3b82f6"},
        ]
        self.alerts = [
            {"id":"a1","title":"AC Power Limit Exceeded","detail":"Air Conditioner in Living Room drew 3.25 kW — limit is 2.0 kW","type":"danger","time":"2 min ago","read":False},
            {"id":"a2","title":"Monthly Budget Warning","detail":"83% of monthly budget consumed — ₹1,248.60 of ₹1,500.00 used","type":"warn","time":"1 hr ago","read":False},
            {"id":"a3","title":"Eco Mode Activated","detail":"Water Heater switched to eco mode automatically during off-peak hours","type":"info","time":"3 hrs ago","read":True},
            {"id":"a4","title":"Device Offline — Smart Plug 3","detail":"Smart Plug 3 (Study Room) lost connection — last seen 14 hrs ago","type":"danger","time":"Yesterday","read":False},
            {"id":"a5","title":"Scheduled Report Generated","detail":"Weekly energy report for Apr 28 – May 4 is ready for download","type":"ok","time":"2 days ago","read":True},
            {"id":"a6","title":"High Usage Hour Detected","detail":"Usage spike of 4.2 kW detected between 7–8 PM — consider off-peak scheduling","type":"warn","time":"3 days ago","read":True},
        ]
        self.threshold = 5.0
        self.messages = []
        # Pre-generate 7 days of hourly history
        self.history = []
        base = datetime.now() - timedelta(days=7)
        for h in range(168):
            t = base + timedelta(hours=h)
            hr = t.hour
            # Realistic usage: higher in morning/evening
            base_kw = 1.5 + 1.5*math.sin((hr-6)*math.pi/12) + random.uniform(-0.3,0.3)
            base_kw = max(0.5, base_kw)
            self.history.append({"ts": t.strftime("%Y-%m-%d %H:%M"), "kw": round(base_kw,2), "kwh": round(base_kw*1,2)})

db = DataStore()

# ─── Serve Frontend ──────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory('public', 'index.html')

# ─── Live Sensor Data ────────────────────────────────────────────────────────
@app.route('/api/live')
def live():
    online = [d for d in db.devices if d["status"]=="on"]
    total_kw = sum(
        d["power"] * (1 + random.uniform(-0.05, 0.05))
        for d in online
    )
    voltage = round(220 + random.uniform(-5,5), 1)
    current = round(total_kw*1000/voltage, 2)
    return jsonify({
        "totalKW": round(total_kw, 2),
        "voltage": voltage,
        "current": current,
        "todayKWH": round(total_kw * 5.2, 2),
        "monthKWH": round(total_kw * 148, 2),
        "cost": round(total_kw * 148 * 2.44, 2),
        "onlineCount": len(online),
        "totalCount": len(db.devices),
        "time": datetime.now().strftime("%H:%M:%S"),
        "devices": [
            {**d, "power": round(d["power"]*(1+random.uniform(-0.05,0.05)),3) if d["status"]=="on" else 0}
            for d in db.devices
        ]
    })

# ─── History ──────────────────────────────────────────────────────────────────
@app.route('/api/history')
def history():
    period = request.args.get('period','daily')
    if period == 'daily':
        # Last 24 hours hourly
        data = db.history[-24:]
    elif period == 'weekly':
        # Daily aggregates last 7 days
        daily = {}
        for h in db.history:
            day = h['ts'][:10]
            daily.setdefault(day, []).append(h['kwh'])
        data = [{"ts": k, "kwh": round(sum(v),1)} for k,v in list(daily.items())[-7:]]
    elif period == 'monthly':
        # Weekly aggregates
        weeks = {}
        for i, h in enumerate(db.history):
            wk = f"Week {i//24//7+1}"
            weeks.setdefault(wk,[]).append(h['kwh'])
        data = [{"ts": k, "kwh": round(sum(v),1)} for k,v in weeks.items()]
    else:
        data = db.history
    return jsonify(data)

# ─── Devices ──────────────────────────────────────────────────────────────────
@app.route('/api/devices')
def get_devices():
    return jsonify(db.devices)

@app.route('/api/devices', methods=['POST'])
def add_device():
    d = request.json
    new_dev = {
        "id": str(uuid.uuid4())[:8],
        "name": d.get("name","New Device"),
        "location": d.get("location","Unknown"),
        "icon": d.get("icon","plug"),
        "status": "on",
        "power": float(d.get("power", 0.5)),
        "today": 0.0,
        "extra": d.get("extra",""),
        "color": d.get("color","#22c55e")
    }
    db.devices.append(new_dev)
    return jsonify(new_dev), 201

@app.route('/api/devices/<dev_id>/toggle', methods=['POST'])
def toggle_device(dev_id):
    for d in db.devices:
        if d["id"] == dev_id:
            d["status"] = "off" if d["status"]=="on" else "on"
            if d["status"]=="off": d["power"]=0.0
            else: d["power"]=round(random.uniform(0.1,2.0),2)
            return jsonify(d)
    return jsonify({"error":"Not found"}), 404

@app.route('/api/devices/<dev_id>', methods=['DELETE'])
def delete_device(dev_id):
    db.devices[:] = [d for d in db.devices if d["id"]!=dev_id]
    return jsonify({"ok":True})

# ─── Threshold ────────────────────────────────────────────────────────────────
@app.route('/api/threshold')
def get_threshold():
    return jsonify({"threshold": db.threshold})

@app.route('/api/threshold', methods=['POST'])
def set_threshold():
    db.threshold = float(request.json.get("threshold", 5.0))
    # Add alert if current exceeds new threshold
    live_data = sum(d["power"] for d in db.devices if d["status"]=="on")
    if live_data > db.threshold:
        db.alerts.insert(0,{"id":str(uuid.uuid4())[:8],"title":"Threshold Updated — Currently Exceeded","detail":f"Current usage {live_data:.2f} kW exceeds new threshold of {db.threshold} kW","type":"danger","time":"Just now","read":False})
    return jsonify({"threshold": db.threshold, "ok": True})

# ─── Alerts ───────────────────────────────────────────────────────────────────
@app.route('/api/alerts')
def get_alerts():
    filter_type = request.args.get('filter','all')
    data = db.alerts
    if filter_type != 'all':
        data = [a for a in data if a['type']==filter_type]
    return jsonify(data)

@app.route('/api/alerts/<alert_id>/read', methods=['POST'])
def mark_read(alert_id):
    for a in db.alerts:
        if a['id']==alert_id:
            a['read']=True
            return jsonify(a)
    return jsonify({"error":"Not found"}),404

@app.route('/api/alerts/clear', methods=['POST'])
def clear_alerts():
    for a in db.alerts: a['read']=True
    return jsonify({"ok":True})

# ─── Report Download ──────────────────────────────────────────────────────────
@app.route('/api/report/download')
def download_report():
    lines = ["IoT Energy Monitoring System - Report\n","="*40+"\n",
             f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n",
             "DEVICE SUMMARY\n","-"*30+"\n"]
    for d in db.devices:
        lines.append(f"{d['name']} ({d['location']}): {d['power']} kW, Today: {d['today']} kWh, Status: {d['status']}\n")
    lines += ["\nALERTS\n","-"*30+"\n"]
    for a in db.alerts:
        lines.append(f"[{a['type'].upper()}] {a['title']} — {a['time']}\n")
    lines += [f"\nThreshold: {db.threshold} kW\n"]
    from flask import Response
    return Response("".join(lines), mimetype='text/plain',
                    headers={"Content-Disposition":"attachment;filename=energy_report.txt"})


if __name__ == '__main__':
    os.makedirs('public', exist_ok=True)
    url = 'http://localhost:5000'
    print(f"🚀 IoT Energy Server → {url}")
    # Auto-open in default browser (Chrome if set as default)
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(debug=False, port=5000)
