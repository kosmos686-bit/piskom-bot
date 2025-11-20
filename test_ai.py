async def ai_answer(text):
    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system",
                 "content": "Ты — вежливый, премиальный ассистент студии ремонта PisKom. "
                            "Пиши коротко, по делу, дружелюбно."
                },
                {"role": "user", "content": text}
            ],
            max_tokens=300
        )
        
        return response.choices[0].message.content

    except Exception as e:
        print("AI error:", e)
        return "Извини, сейчас не могу ответить — попробуй написать ещё раз 😊"
