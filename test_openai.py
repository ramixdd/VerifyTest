import openai

client = openai.OpenAI(api_key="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")

response = client.chat.completions.create(
    model="gpt-3.5-turbo",
    messages=[
        {"role": "user", "content": "Is the Earth round? Answer with True, False, or Research."}
    ],
    temperature=0,
    max_tokens=5
)

print(response.choices[0].message.content.strip())