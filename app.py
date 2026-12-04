from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, Response
import sqlite3, os, csv, io, random
from datetime import datetime, timedelta
from functools import wraps

app=Flask(__name__); app.secret_key=os.environ.get("SECRET_KEY","demo-secret-change-me")
DB=os.path.join(os.path.dirname(__file__),"metro.db")
SEED=["PCMC","Sant Tukaram Nagar","Bhosari","Kasarwadi","Phugewadi","Dapodi","Bopodi","Khadki","Range Hills","Shivajinagar","Civil Court","PMC","Deccan Gymkhana","Garware College","Nal Stop","Vanaz"]

def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c

def init():
    with conn() as d:
        d.execute("CREATE TABLE IF NOT EXISTS stations(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,line TEXT NOT NULL,status TEXT DEFAULT 'Operational')")
        d.execute("""CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,station_id INTEGER NOT NULL,direction TEXT NOT NULL,
        count INTEGER NOT NULL CHECK(count>=0),recorded_at TEXT NOT NULL,source TEXT DEFAULT 'Manual',
        FOREIGN KEY(station_id) REFERENCES stations(id) ON DELETE CASCADE)""")
        if d.execute("SELECT COUNT(*) FROM stations").fetchone()[0]==0:
            d.executemany("INSERT INTO stations(name,line) VALUES(?,?)",[(n,"Red Line" if i<11 else "Purple Line") for i,n in enumerate(SEED)])
        if d.execute("SELECT COUNT(*) FROM records").fetchone()[0]==0:
            ids=[x["id"] for x in d.execute("SELECT id FROM stations")]
            now=datetime.now().replace(minute=0,second=0,microsecond=0); random.seed(8)
            for day in range(14,-1,-1):
                for hour in range(6,23):
                    for sid in ids:
                        rush=1.8 if hour in [8,9,10,18,19,20] else 1
                        n=int(random.randint(30,100)*rush*random.uniform(.8,1.2))
                        t=(now-timedelta(days=day)).replace(hour=hour).isoformat(timespec="minutes")
                        d.execute("INSERT INTO records(station_id,direction,count,recorded_at,source) VALUES(?,?,?,?,?)",(sid,random.choice(["Towards PCMC","Towards Swargate"]),n,t,"Demo data"))
        d.commit()
init()

def auth(f):
    @wraps(f)
    def w(*a,**k):
        if not session.get("ok"): return redirect(url_for("login"))
        return f(*a,**k)
    return w

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        if request.form.get("username")=="admin" and request.form.get("password")=="admin123":
            session["ok"]=True; return redirect(url_for("home"))
        flash("Incorrect login details","error")
    return render_template("login.html")
@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("login"))

@app.route("/")
@auth
def home():
    with conn() as d:
        stations=d.execute("SELECT COUNT(*) FROM stations").fetchone()[0]
        total=d.execute("SELECT COALESCE(SUM(count),0) FROM records WHERE date(recorded_at)=(SELECT date(MAX(recorded_at)) FROM records)").fetchone()[0]
        nr=d.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        recent=d.execute("SELECT r.*,s.name FROM records r JOIN stations s ON s.id=r.station_id ORDER BY recorded_at DESC LIMIT 8").fetchall()
        top=d.execute("SELECT s.name,SUM(r.count) total FROM stations s LEFT JOIN records r ON r.station_id=s.id AND datetime(r.recorded_at)>=datetime('now','-24 hours') GROUP BY s.id ORDER BY total DESC LIMIT 6").fetchall()
        hours=d.execute("SELECT strftime('%H',recorded_at) h,SUM(count) total FROM records WHERE date(recorded_at)=(SELECT date(MAX(recorded_at)) FROM records) GROUP BY h ORDER BY h").fetchall()
    return render_template("home.html",stations=stations,total=total,nr=nr,recent=recent,top=top,hours=hours)

@app.route("/stations",methods=["GET","POST"])
@auth
def stations_page():
    with conn() as d:
        if request.method=="POST":
            try:
                d.execute("INSERT INTO stations(name,line,status) VALUES(?,?,?)",(request.form["name"].strip(),request.form["line"].strip(),request.form.get("status","Operational"))); d.commit(); flash("Station added","success")
            except Exception: flash("Station name must be unique and all fields are required","error")
            return redirect(url_for("stations_page"))
        rows=d.execute("SELECT s.*,COUNT(r.id) n FROM stations s LEFT JOIN records r ON r.station_id=s.id GROUP BY s.id ORDER BY s.name").fetchall()
    return render_template("stations.html",stations=rows)
@app.post("/stations/delete/<int:i>")
@auth
def station_delete(i):
    with conn() as d: d.execute("DELETE FROM stations WHERE id=?",(i,)); d.commit()
    flash("Station deleted","success"); return redirect(url_for("stations_page"))

@app.route("/records",methods=["GET","POST"])
@auth
def records_page():
    with conn() as d:
        if request.method=="POST":
            try:
                n=int(request.form["count"])
                if n<0: raise ValueError()
                d.execute("INSERT INTO records(station_id,direction,count,recorded_at,source) VALUES(?,?,?,?,?)",(int(request.form["station_id"]),request.form["direction"],n,request.form["recorded_at"],"Manual")); d.commit(); flash("Passenger record saved","success")
            except Exception: flash("Please enter valid record details","error")
            return redirect(url_for("records_page"))
        ss=d.execute("SELECT * FROM stations ORDER BY name").fetchall()
        rr=d.execute("SELECT r.*,s.name FROM records r JOIN stations s ON s.id=r.station_id ORDER BY recorded_at DESC LIMIT 100").fetchall()
    return render_template("records.html",stations=ss,records=rr,now=datetime.now().strftime("%Y-%m-%dT%H:%M"))
@app.post("/records/delete/<int:i>")
@auth
def record_delete(i):
    with conn() as d: d.execute("DELETE FROM records WHERE id=?",(i,)); d.commit()
    flash("Record deleted","success"); return redirect(url_for("records_page"))

@app.route("/analytics")
@auth
def analytics():
    with conn() as d:
        hourly=d.execute("SELECT strftime('%H',recorded_at) h,SUM(count) total FROM records WHERE date(recorded_at)=(SELECT date(MAX(recorded_at)) FROM records) GROUP BY h ORDER BY h").fetchall()
        by=d.execute("SELECT s.name,SUM(r.count) total FROM records r JOIN stations s ON s.id=r.station_id WHERE datetime(r.recorded_at)>=datetime('now','-7 days') GROUP BY s.id ORDER BY total DESC LIMIT 10").fetchall()
        daily=d.execute("SELECT date(recorded_at) day,SUM(count) total FROM records GROUP BY day ORDER BY day DESC LIMIT 7").fetchall()
    return render_template("analytics.html",hourly=hourly,by=by,daily=list(reversed(daily)))

@app.route("/prediction")
@auth
def prediction():
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error
    with conn() as d:
        ss=d.execute("SELECT * FROM stations ORDER BY name").fetchall()
    sid=request.args.get("station_id",type=int) or (ss[0]["id"] if ss else None); result=None
    if sid:
        with conn() as d:
            rows=d.execute("SELECT strftime('%Y-%m-%d %H:00',recorded_at) h,SUM(count) total FROM records WHERE station_id=? GROUP BY h ORDER BY h",(sid,)).fetchall()
            station=d.execute("SELECT name FROM stations WHERE id=?",(sid,)).fetchone()
        if len(rows)>=24:
            vals=[float(r["total"]) for r in rows]; times=[datetime.strptime(r["h"],"%Y-%m-%d %H:%M") for r in rows]
            X=[]; y=[]
            for i in range(3,len(vals)):
                X.append([times[i].hour,times[i].weekday(),vals[i-1],vals[i-2],vals[i-3]]); y.append(vals[i])
            split=max(1,int(len(X)*.8)); model=RandomForestRegressor(n_estimators=120,max_depth=8,random_state=42)
            model.fit(X[:split],y[:split]); mae=round(float(mean_absolute_error(y[split:],model.predict(X[split:]))),2) if split<len(X) else None
            model.fit(X,y); hist=vals[:]; forecast=[]
            for k in range(1,7):
                t=times[-1]+timedelta(hours=k); p=max(0,round(float(model.predict([[t.hour,t.weekday(),hist[-1],hist[-2],hist[-3]]])[0])))
                forecast.append({"time":t.strftime("%d %b %H:%M"),"count":p}); hist.append(p)
            result={"station":station["name"],"forecast":forecast,"mae":mae,"observations":len(rows)}
        else: result={"error":"At least 24 hourly observations are needed."}
    return render_template("prediction.html",stations=ss,sid=sid,result=result)

@app.route("/api/summary")
@auth
def summary():
    with conn() as d: rows=d.execute("SELECT s.name,COALESCE(SUM(r.count),0) total FROM stations s LEFT JOIN records r ON r.station_id=s.id AND datetime(r.recorded_at)>=datetime('now','-24 hours') GROUP BY s.id ORDER BY total DESC").fetchall()
    return jsonify([dict(x) for x in rows])
@app.route("/export")
@auth
def export():
    out=io.StringIO(); w=csv.writer(out); w.writerow(["ID","Station","Direction","Passenger count","Recorded at","Source"])
    with conn() as d:
        for r in d.execute("SELECT r.id,s.name,r.direction,r.count,r.recorded_at,r.source FROM records r JOIN stations s ON s.id=r.station_id ORDER BY recorded_at DESC"): w.writerow(list(r))
    return Response(out.getvalue(),mimetype="text/csv",headers={"Content-Disposition":"attachment; filename=metro_records.csv"})

if __name__=="__main__": app.run(debug=True)
