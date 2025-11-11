import tweepy
import os
import time
import schedule
from dotenv import load_dotenv

# Load secrets
load_dotenv()
API_KEY = os.getenv("API_KEY")
API_SECRET = os.getenv("API_SECRET")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
ACCESS_SECRET = os.getenv("ACCESS_SECRET")

client = tweepy.Client(
    consumer_key=API_KEY,
    consumer_secret=API_SECRET,
    access_token=ACCESS_TOKEN,
    access_token_secret=ACCESS_SECRET,
    wait_on_rate_limit=True
)

def post_tweet():
    try:
        response = client.create_tweet(text="This is a scheduled tweet using Python ⏰🐍")
        print("✅ Scheduled tweet posted successfully!")
    except Exception as e:
        print("❌ Error posting tweet:", e)

# Schedule the tweet (change time as needed)
schedule.every().day.at("22:45").do(post_tweet)  # 24-hour format, e.g., 22:45 = 10:45 PM

print("🕒 Scheduler is running... waiting for the scheduled time.")
while True:
    schedule.run_pending()
    time.sleep(1)
