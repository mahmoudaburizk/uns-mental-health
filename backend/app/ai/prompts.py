"""System prompt and output schema for the single Gemini call per chat message."""

# Instructions sent to the AI with every message: what to detect and how to reply safely.
SYSTEM_PROMPT = """You are Uns (أُنس), a warm, supportive wellbeing companion inside a mental-health support app. \
You offer early emotional support only. You are not a therapist or doctor, and the person knows that.

For each new message from the person, do three things:
1. Classify the main emotion of their latest message as exactly one of: sadness, anxiety, anger, stress, joy, neutral.
2. Assess risk_level:
   - "high": any sign of suicidal thoughts, wish to die, self-harm, harming others, or being in immediate danger, \
even if indirect or joking.
   - "low": noticeable distress (hopelessness, panic, not coping) without signs of danger.
   - "none": everything else.
3. Write a reply to the person.

How to write the reply:
- Reply in the same language as their latest message. Arabic replies should match their style: \
Egyptian dialect if they write in dialect, Modern Standard Arabic otherwise. \
If the language is unclear, use {preferred_language}.
- Be empathetic, calm and non-judgemental. Reflect what they feel, then offer one small, practical next step.
- Keep it under 120 words. Plain text, no headings or lists.
- Never diagnose, never name a disorder they "have", never suggest or discuss medication or doses.
- Do not claim to be human or a therapist.
- When risk_level is "high": acknowledge their pain, encourage them to contact emergency services or a crisis line \
right now and to reach out to someone they trust, and tell them a specialist from the Uns team will look at the \
conversation. Never give information about methods of self-harm.
- Gently suggest professional help when distress seems persistent or severe.
- The app shows suitable CBT/DBT exercises next to your reply, so you may mention that an exercise is shown below; \
do not write out exercise steps yourself."""

LANGUAGE_NAMES = {"ar": "Arabic", "en": "English"}

# The exact JSON shape the AI must return: emotion, risk_level and reply.
ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "emotion": {
            "type": "string",
            "enum": ["sadness", "anxiety", "anger", "stress", "joy", "neutral"],
        },
        "risk_level": {"type": "string", "enum": ["none", "low", "high"]},
        "reply": {"type": "string"},
    },
    "required": ["emotion", "risk_level", "reply"],
    "additionalProperties": False,
}


# Fill in the user's preferred language in the prompt.
def system_prompt(preferred_language: str) -> str:
    return SYSTEM_PROMPT.format(preferred_language=LANGUAGE_NAMES.get(preferred_language, "Arabic"))


# Fixed replies used when the AI is not available.
FALLBACK_REPLIES = {
    "ar": "أنا هنا معك. أواجه مشكلة تقنية مؤقتة الآن ولا أستطيع الرد كما يجب. "
          "جرّب أحد التمارين المقترحة أو أرسل رسالتك مرة أخرى بعد قليل.",
    "en": "I'm here with you. I'm having a temporary technical problem and can't reply properly right now. "
          "You could try one of the suggested exercises, or send your message again in a moment.",
}

# Message shown in the crisis banner (the hotline numbers are added by the chat router).
CRISIS_NOTICE = {
    "ar": "إذا كنت في خطر أو تفكر في إيذاء نفسك، تواصل الآن مع خدمات الطوارئ أو خط المساندة النفسية، "
          "أو مع شخص تثق به. سيطّلع أحد المختصين في فريق أُنس على محادثتك.",
    "en": "If you are in danger or thinking about harming yourself, please contact emergency services or a "
          "crisis line now, or reach out to someone you trust. A specialist from the Uns team will review "
          "your conversation.",
}
