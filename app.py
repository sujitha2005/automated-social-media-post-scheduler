from flask import Flask, render_template, request, redirect, url_for
from flask_login import (
    LoginManager, login_user, login_required,
    logout_user, current_user, UserMixin
)
from werkzeug.security import generate_password_hash, check_password_hash
import tweepy, os, sqlite3, smtplib
from email.message import EmailMessage
from plyer import notification
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
from dotenv import load_dotenv

# --- Flask Setup ---
app = Flask(__name__)
app.secret_key = "super_secret_key"
app.config["UPLOAD_FOLDER"] = "uploads"
os.makedirs("uploads", exist_ok=True)

# --- Load Environment Variables ---
load_dotenv()
API_KEY = os.getenv("API_KEY")
API_SECRET = os.getenv("API_SECRET")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
ACCESS_SECRET = os.getenv("ACCESS_SECRET")

EMAIL_NOTIF = os.getenv("EMAIL_NOTIF", "false").lower() in ("1", "true", "yes")
SMTP_SERVER = os.getenv("SMTP_SERVER")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
NOTIF_RECIPIENT = os.getenv("NOTIF_RECIPIENT") or EMAIL_ADDRESS

# --- Twitter Auth ---
client = tweepy.Client(
    consumer_key=API_KEY,
    consumer_secret=API_SECRET,
    access_token=ACCESS_TOKEN,
    access_token_secret=ACCESS_SECRET,
    wait_on_rate_limit=True
)

# --- Flask Login ---
login_manager = LoginManager()
login_manager.login_view = "home"
login_manager.init_app(app)

# --- Database ---
def init_db():
    with sqlite3.connect("tweets.db") as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        password TEXT NOT NULL
                    )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS tweets (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        text TEXT,
                        image TEXT,
                        time TEXT,
                        status TEXT,
                        FOREIGN KEY(user_id) REFERENCES users(id)
                    )''')

init_db()

# --- User Model ---
class User(UserMixin):
    def __init__(self, id_, username, password):
        self.id = id_
        self.username = username
        self.password = password

    @staticmethod
    def get(user_id):
        with sqlite3.connect("tweets.db") as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE id=?", (user_id,))
            row = cur.fetchone()
        if row:
            return User(row[0], row[1], row[2])
        return None

@login_manager.user_loader
def load_user(user_id):
    return User.get(user_id)

# --- Notifications ---
def send_email_notification(subject, body):
    if not EMAIL_NOTIF:
        return False
    try:
        msg = EmailMessage()
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = NOTIF_RECIPIENT
        msg["Subject"] = subject
        msg.set_content(body[:1000])

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            smtp.send_message(msg)
        print("📧 Email sent!")
        return True
    except Exception as e:
        print("❌ Email failed:", e)
        return False

def notify_desktop(title, message):
    try:
        notification.notify(title=title, message=message, timeout=5)
        print("🔔 Desktop notification shown")
    except Exception as e:
        print("❌ Notification failed:", e)

# --- Tweet Posting ---
def post_tweet(tweet_id, text, image_path, user_id):
    try:
        if image_path and os.path.exists(image_path):
            client.create_tweet(text=text)
        else:
            client.create_tweet(text=text)

        with sqlite3.connect("tweets.db") as conn:
            conn.execute("UPDATE tweets SET status=? WHERE id=?", ("Posted", tweet_id))
            conn.commit()

        msg = f"✅ Tweet {tweet_id} posted at {datetime.now().strftime('%H:%M:%S')}\n{text}"
        notify_desktop("Tweet Posted Successfully", msg)
        send_email_notification("Tweet Posted Successfully", msg)
        print(msg)
    except Exception as e:
        with sqlite3.connect("tweets.db") as conn:
            conn.execute("UPDATE tweets SET status=? WHERE id=?", ("Error", tweet_id))
            conn.commit()
        msg = f"❌ Tweet {tweet_id} failed: {e}"
        notify_desktop("Tweet Failed", msg)
        send_email_notification("Tweet Failed", msg)
        print(msg)

scheduler = BackgroundScheduler()
scheduler.start()

# --- Routes ---
@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        form_type = request.form.get("form_type")

        if form_type == "register":
            username = request.form["username"].strip()
            password = request.form["password"].strip()
            hashed_pw = generate_password_hash(password)
            with sqlite3.connect("tweets.db") as conn:
                cur = conn.cursor()
                try:
                    cur.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_pw))
                    conn.commit()
                except sqlite3.IntegrityError:
                    return render_template("home.html", error="❌ Username already exists!")
            return render_template("home.html", success="✅ Account created! You can now log in.")

        elif form_type == "login":
            username = request.form["username"]
            password = request.form["password"]
            with sqlite3.connect("tweets.db") as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM users WHERE username=?", (username,))
                row = cur.fetchone()
            if row and check_password_hash(row[2], password):
                user = User(row[0], row[1], row[2])
                login_user(user)
                return redirect(url_for("index"))
            return render_template("home.html", error="❌ Invalid credentials!")

    return render_template("home.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/index", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        tweet_text = request.form["tweet"]
        post_time = request.form["time"]
        image_file = request.files["image"]
        image_path = None

        if image_file and image_file.filename != "":
            image_path = os.path.join(app.config["UPLOAD_FOLDER"], image_file.filename)
            image_file.save(image_path)

        with sqlite3.connect("tweets.db") as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO tweets (user_id, text, image, time, status) VALUES (?, ?, ?, ?, ?)",
                        (current_user.id, tweet_text, image_path, post_time, "Pending"))
            tweet_id = cur.lastrowid
            conn.commit()

        schedule_time = datetime.strptime(post_time, "%H:%M").time()
        scheduler.add_job(post_tweet, "cron", hour=schedule_time.hour, minute=schedule_time.minute,
                          args=[tweet_id, tweet_text, image_path, current_user.id])
        return redirect(url_for("dashboard"))

    return render_template("index.html")

@app.route("/dashboard")
@login_required
def dashboard():
    with sqlite3.connect("tweets.db") as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM tweets WHERE user_id=? ORDER BY id DESC", (current_user.id,))
        tweets = cur.fetchall()
    return render_template("dashboard.html", tweets=tweets)

if __name__ == "__main__":
    app.run(debug=True)
