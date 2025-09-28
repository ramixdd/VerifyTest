from flask import Flask, request, render_template_string
import openai
import requests

app = Flask(__name__)

# Your API keys
OPENAI_API_KEY = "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"
GOOGLE_API_KEY = "AIzaSyAvSuxpJfgNt7eWgEGroIDiEJugLVEgEso"
SEARCH_ENGINE_ID = "65302d63de1d44d17"

# Setup OpenAI client
client = openai.OpenAI(api_key=OPENAI_API_KEY)

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Fact Checker</title>
    <style>
        body { font-family: Arial; text-align: center; background-color: #f4f6f7; padding: 30px; }
        input[type="text"] { width: 350px; padding: 10px; font-size: 16px; }
        button { padding: 10px 20px; font-size: 16px; margin-top: 10px; }
        .result { font-size: 20px; margin-top: 30px; }
        .green { color: green; }
        .red { color: red; }
        .yellow { color: orange; }
        .warning { color: darkorange; }
        .article-box { background: #fff; padding: 15px; margin: 10px auto; width: 90%; max-width: 600px; box-shadow: 0 0 5px rgba(0,0,0,0.1); text-align: left; }
    </style>
</head>
<body>
    <h1>Fact Checking System</h1>
    <form method="POST">
        <input type="text" name="claim" placeholder="e.g. The Earth is flat" required value="{{ claim }}">
        <br>
        <button type="submit" name="action" value="check">Check</button>
        {% if show_check_button %}
        <button type="submit" name="action" value="check_more">Too lazy? Check for me</button>
        {% endif %}
    </form>

    {% if warning %}
    <div class="result warning">
        <strong>{{ warning }}</strong>
    </div>
    {% endif %}

    {% if result %}
    <div class="result {{ color }}">
        <strong>{{ result }}</strong>
    </div>
    {% endif %}

    {% if explanation %}
    <div class="result" style="margin-top: 10px; font-size: 16px;">
        <strong>Explanation:</strong><br>{{ explanation }}
    </div>
    {% endif %}

    {% if articles %}
    <h3>Related News Articles:</h3>
    {% for article in articles %}
    <div class="article-box">
        <h4><a href="{{ article.url }}" target="_blank">{{ article.title }}</a></h4>
        <p>{{ article.description }}</p>
        <p><i>{{ article.source.name }}</i></p>
    </div>
    {% endfor %}
    {% endif %}
</body>
</html>
'''

def is_claim_valid(claim):
    prompt = f"""
You are checking if a text is suitable for fact-checking.

A good fact-checkable input is:
- A claim (e.g., "The Earth is flat", "Aliens built the pyramids")
- A theory (e.g., "Aliens exist", "Do aliens exist?", "Do ghosts exist?")
- A verifiable statement (e.g., "Tables are made of wood", "COVID-19 vaccines save lives")
- A question about factual topics (e.g., "Is the Sun a star?", "Do plants produce oxygen?")
- A history question or statement ("Is Christopher Columbus the first human in North America?", "Alexandar the great is not real")
- Real-Time world questions or statements ("Is the war in Ukraine still going?", "Cars are not allowed in Switzerland")

Bad inputs:
- Personal statements (e.g., "I am a dragon", "I feel happy", "I like big dogs", "My cat loves me")
- Recipe or instruction requests (e.g., "How to make pancakes", "How do I fly a plane?", "How to prank a friend?", "How do I plant an apple tree?")
- Nonsense or irrelevant statements or fantasy about oneself (e.g., "I am a dragon", "I like to walk")
- Mathematical questions and claims (e.g., "What is 1 + 1", "2 + 2 = 4")

Given this, check the following input:

"{claim}"

If it can be reasonably fact-checked, answer only "Yes".
If it is not suitable for fact-checking, answer only "No".
"""
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=5,
            temperature=0
        )
        answer = response.choices[0].message.content.strip().lower()
        return "yes" in answer
    except Exception as e:
        print("Claim validation error:", e)
        return True


def classify_claim_gpt(claim):
    prompt = f"Classify this claim as True, False, or Research (if unclear): \"{claim}\". Only return one word."
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=3,
            temperature=0
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print("Classification error:", e)
        return "Research"

def explain_claim_gpt(claim):
    try:
        prompt = f"Please provide a brief explanation or expert opinion about the following claim:\n\"{claim}\""
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=250,
            temperature=0.7
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print("Explanation error:", e)
        return "Could not generate an explanation."

def fetch_articles(claim):
    try:
        query = '+'.join(claim.split())  # Make search URL friendly
        url = f"https://www.googleapis.com/customsearch/v1?q={query}&cx={SEARCH_ENGINE_ID}&key={GOOGLE_API_KEY}"

        response = requests.get(url)
        if response.status_code == 200:
            results = response.json().get('items', [])
            articles = []
            for item in results:
                articles.append({
                    "title": item.get("title"),
                    "description": item.get("snippet"),
                    "url": item.get("link"),
                    "source": {"name": item.get("displayLink")}
                })
            return articles[:5]
        return []
    except Exception as e:
        print("Google Search error:", e)
        return []

@app.route("/", methods=["GET", "POST"])
def home():
    result = ""
    explanation = ""
    color = ""
    articles = []
    show_check_button = False
    warning = ""
    claim = ""

    if request.method == "POST":
        claim = request.form.get("claim", "")
        action = request.form.get("action", "check")

        if action == "check":
            if is_claim_valid(claim):
                label = classify_claim_gpt(claim)

                if "true" in label.lower():
                    result = "This claim appears to be TRUE."
                    color = "green"
                elif "false" in label.lower():
                    result = "This claim may be FALSE or misleading."
                    color = "red"
                else:
                    result = "This claim might require further research."
                    color = "yellow"
                    show_check_button = True

                explanation = explain_claim_gpt(claim)
            else:
                warning = "Our system only verifies facts, claims, and theories. Please enter one to continue."

        elif action == "check_more":
            explanation = explain_claim_gpt(claim)
            articles = fetch_articles(claim)
            result = "Explanation based on further research:"
            color = "yellow"

    return render_template_string(
        HTML_TEMPLATE,
        result=result,
        color=color,
        explanation=explanation,
        articles=articles,
        show_check_button=show_check_button,
        warning=warning,
        claim=claim
    )

if __name__ == "__main__":
    app.run(debug=True)