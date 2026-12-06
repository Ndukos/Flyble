import os, sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash

app=Flask(__name__)
app.secret_key=os.environ.get("SECRET_KEY","replace-this-secret")
DB=os.path.join(os.path.dirname(__file__),"privatewings.db")

def conn():
    if "db" not in g:
        g.db=sqlite3.connect(DB); g.db.row_factory=sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    c=g.pop("db",None)
    if c: c.close()

def init_db():
    c=sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT DEFAULT 'customer',created TEXT);
    CREATE TABLE IF NOT EXISTS flights(id INTEGER PRIMARY KEY,origin TEXT,destination TEXT,departure_date TEXT,departure_time TEXT,aircraft TEXT,seats INTEGER,price REAL,status TEXT DEFAULT 'available',description TEXT);
    CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,user_id INTEGER,flight_id INTEGER,passengers INTEGER,phone TEXT,notes TEXT,status TEXT DEFAULT 'enquiry',created TEXT);
    """)
    if c.execute("SELECT COUNT(*) FROM flights").fetchone()[0]==0:
        c.executemany("INSERT INTO flights(origin,destination,departure_date,departure_time,aircraft,seats,price,description) VALUES(?,?,?,?,?,?,?,?)",[
        ("Nairobi, Kenya","Zanzibar, Tanzania","2027-01-18","09:30","Cessna Citation XLS",7,8900,"Illustrative listing; operator confirmation required."),
        ("Dubai, UAE","Riyadh, Saudi Arabia","2027-01-22","14:00","Embraer Phenom 300",6,7200,"Illustrative listing; operator confirmation required."),
        ("London, UK","Nice, France","2027-02-03","11:15","Gulfstream G450",12,18900,"Illustrative listing; operator confirmation required."),
        ("Cape Town, South Africa","Johannesburg, South Africa","2027-02-11","16:45","Hawker 800XP",8,9900,"Illustrative listing; operator confirmation required.")])
    email=os.environ.get("ADMIN_EMAIL","admin@flyble.local")
    if not c.execute("SELECT id FROM users WHERE email=?",(email,)).fetchone():
        c.execute("INSERT INTO users(name,email,password,role,created) VALUES(?,?,?,?,?)",("Flyble Admin",email,generate_password_hash(os.environ.get("ADMIN_PASSWORD","ChangeMe123!")),"admin",datetime.utcnow().isoformat()))
    c.commit(); c.close()

def login_required(fn):
    @wraps(fn)
    def w(*a,**k):
        if not session.get("uid"): return redirect(url_for("login",next=request.path))
        return fn(*a,**k)
    return w
def admin_required(fn):
    @wraps(fn)
    def w(*a,**k):
        if session.get("role")!="admin": abort(403)
        return fn(*a,**k)
    return w

@app.before_request
def setup():
    if not os.path.exists(DB): init_db()
@app.context_processor
def context(): return {"current_user":session.get("name"),"user_role":session.get("role")}

@app.route("/")
def home():
    return render_template("index.html",flights=conn().execute("SELECT * FROM flights WHERE status='available' ORDER BY departure_date LIMIT 3").fetchall())

@app.route("/flights")
def flights():
    origin=request.args.get("origin","").strip()
    destination=request.args.get("destination","").strip()
    date=request.args.get("date","").strip()
    aircraft=request.args.get("aircraft","").strip()
    q=request.args.get("q","").strip()
    try:
        passengers=max(1,min(int(request.args.get("passengers","1")),100))
    except (TypeError,ValueError):
        passengers=1

    sql="SELECT * FROM flights WHERE status='available' AND COALESCE(seats,0)>=?"
    args=[passengers]
    if origin:
        sql+=" AND origin LIKE ?"; args.append(f"%{origin}%")
    if destination:
        sql+=" AND destination LIKE ?"; args.append(f"%{destination}%")
    if date:
        sql+=" AND departure_date=?"; args.append(date)
    if aircraft:
        sql+=" AND aircraft LIKE ?"; args.append(f"%{aircraft}%")
    if q:
        sql+=" AND (origin LIKE ? OR destination LIKE ? OR aircraft LIKE ?)"
        args.extend([f"%{q}%"]*3)
    results=conn().execute(sql+" ORDER BY departure_date, departure_time",args).fetchall()
    return render_template("flights.html",flights=results,origin=origin,destination=destination,date=date,aircraft=aircraft,q=q,passengers=passengers)

@app.route("/flight/<int:fid>")
def flight(fid):
    f=conn().execute("SELECT * FROM flights WHERE id=?",(fid,)).fetchone()
    if not f: abort(404)
    return render_template("flight.html",flight=f)
@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); pw=request.form.get("password","")
        if not name or not email or len(pw)<8: flash("Enter your details and a password of at least 8 characters.","error")
        else:
            try:
                conn().execute("INSERT INTO users(name,email,password,created) VALUES(?,?,?,?)",(name,email,generate_password_hash(pw),datetime.utcnow().isoformat())); conn().commit()
                flash("Account created. Please sign in.","success"); return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("Email already registered.","error")
    return render_template("auth.html",mode="register")
@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=conn().execute("SELECT * FROM users WHERE email=?",(request.form.get("email","").lower(),)).fetchone()
        if u and check_password_hash(u["password"],request.form.get("password","")):
            session.update(uid=u["id"],name=u["name"],role=u["role"]); return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Email or password incorrect.","error")
    return render_template("auth.html",mode="login")
@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("home"))
@app.route("/dashboard")
@login_required
def dashboard():
    rows=conn().execute("SELECT b.*,f.origin,f.destination,f.departure_date,f.aircraft FROM bookings b JOIN flights f ON f.id=b.flight_id WHERE b.user_id=? ORDER BY b.id DESC",(session["uid"],)).fetchall()
    return render_template("dashboard.html",bookings=rows)
@app.route("/book/<int:fid>",methods=["POST"])
@login_required
def book(fid):
    f=conn().execute("SELECT * FROM flights WHERE id=? AND status='available'",(fid,)).fetchone()
    if not f: abort(404)
    n=max(1,min(int(request.form.get("passengers",1)),f["seats"]))
    conn().execute("INSERT INTO bookings(user_id,flight_id,passengers,phone,notes,created) VALUES(?,?,?,?,?,?)",(session["uid"],fid,n,request.form.get("phone",""),request.form.get("notes",""),datetime.utcnow().isoformat()))
    conn().commit(); flash("Enquiry sent. Flight availability and final terms require operator confirmation.","success")
    return redirect(url_for("dashboard"))
@app.route("/admin")
@login_required
@admin_required
def admin():
    fs=conn().execute("SELECT * FROM flights ORDER BY departure_date").fetchall()
    bs=conn().execute("SELECT b.*,u.name,u.email,f.origin,f.destination,f.departure_date FROM bookings b JOIN users u ON u.id=b.user_id JOIN flights f ON f.id=b.flight_id ORDER BY b.id DESC").fetchall()
    return render_template("admin.html",flights=fs,bookings=bs)
@app.route("/admin/flights",methods=["POST"])
@login_required
@admin_required
def add_flight():
    x=[request.form.get(k,"").strip() for k in ("origin","destination","departure_date","departure_time","aircraft")]
    try:
        seats=int(request.form.get("seats",6)); price=float(request.form.get("price",0))
        if not all([x[0],x[1],x[2],x[4]]) or seats<1 or price<=0: raise ValueError()
        conn().execute("INSERT INTO flights(origin,destination,departure_date,departure_time,aircraft,seats,price,description) VALUES(?,?,?,?,?,?,?,?)",(*x,seats,price,request.form.get("description",""))); conn().commit(); flash("Flight added.","success")
    except ValueError: flash("Check flight details, seats and price.","error")
    return redirect(url_for("admin"))
@app.route("/admin/booking/<int:bid>",methods=["POST"])
@login_required
@admin_required
def update_booking(bid):
    s=request.form.get("status")
    if s not in ("enquiry","contacted","confirmed","cancelled"): abort(400)
    conn().execute("UPDATE bookings SET status=? WHERE id=?",(s,bid)); conn().commit()
    return redirect(url_for("admin"))
@app.route("/health")
def health(): return {"status":"ok","app":"Flyble"}
if __name__=="__main__":
    init_db(); app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
