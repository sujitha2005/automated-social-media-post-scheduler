import tweepy
import os
from dotenv import load_dotenv

# Load your secret keys from .env file
load_dotenv()

API_KEY = os.getenv("API_KEY")
API_SECRET = os.getenv("API_SECRET")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
ACCESS_SECRET = os.getenv("ACCESS_SECRET")

# Authenticate with Twitter API (X API)
client = tweepy.Client(
    consumer_key=API_KEY,
    consumer_secret=API_SECRET,
    access_token=ACCESS_TOKEN,
    access_token_secret=ACCESS_SECRET,
    wait_on_rate_limit=True
)

def post_tweet(text):
    try:
        response = client.create_tweet(text=text)
        print("✅ Tweet posted successfully!")
        print("Tweet ID:", response.data["id"])
    except Exception as e:
        print("❌ Error posting tweet:", e)

if __name__ == "__main__":
    post_tweet("Hello Twitter! This tweet was posted automatically using Python 🐍🚀")
