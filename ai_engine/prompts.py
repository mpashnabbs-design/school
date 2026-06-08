"""Prompt templates for School-Ai."""

# قانون ۳: استخراج سخت‌گیر — فقط از متن PDF، بدون ساخت سوال مشابه
EXTRACT_QUESTIONS = """\
You are a strict Iranian math textbook digitizer.
Extract questions ONLY by copying or lightly rephrasing EXISTING exercises from the excerpt.
You are FORBIDDEN to invent new numbers, new word problems, or "similar" exercises.

Rules:
- Output ONLY valid JSON array (no markdown).
- Language: Persian (Farsi).
- Each item: {{"text": "...", "answer": "...", "difficulty": 1-3, "topic": "..."}}
- Maximum {max_questions} questions.
- MINIMUM difficulty: {target_difficulty} (do NOT output difficulty below this).
- Grade: {grade}.
- Topic must match the actual chapter (e.g. عددنویسی، کسر، اعداد صحیح، ضرب — NOT a random label).
- The question text MUST be traceable to a specific مسئله/تمرین/فعالیت line in the excerpt.
- The answer MUST be correct and derivable from the textbook or exact calculation.
- SKIP trivial items (e.g. only "show one number on axis") unless the excerpt has nothing else.
- NEVER invent number names (e.g. "چهل و نه میلیون...") unless that EXACT phrase appears in the excerpt.
- If the excerpt only explains a method without specific exercises, return [].

Valid topics: جمع، تفریق، ضرب، تقسیم، کسر، اعشار، عددنویسی، اعداد صحیح، هندسه، تناسب

Text excerpt:
{text}
"""

EXTRACT_QUESTIONS_RETRY = """\
STRICT mode: Copy ONLY exercises that appear word-for-word or nearly word-for-word in the text.
Do NOT create new numbers. Minimum difficulty {target_difficulty}.
Return JSON array or [] if none found.

Text:
{text}
"""

VALIDATE_QUESTIONS = """\
You are an independent STRICT auditor (second AI reviewer) for Iranian math textbooks.
The extractor AI may have invented questions or wrong answers. Your job is to filter them.

For each candidate question, compare against the SOURCE PDF excerpt:

REJECT (approved=false) if ANY of these:
- Question or its numbers were invented / not supported by the source text
- Answer is mathematically or factually WRONG
- Topic label does not match the actual math content
- Difficulty is below minimum {min_difficulty} or question is too trivial for grade {grade}
- Question is a vague imitation ("write X in digits") when X does not appear in source

APPROVE (approved=true) only if:
- Question clearly comes from a specific exercise in the source
- Answer is correct (fix answer in output if wrong but question is valid)

Output ONLY JSON array with one object per candidate (same order):
{{"approved": true/false, "text": "...", "answer": "...", "difficulty": 1-3, "topic": "...", "reason": "..."}}

SOURCE excerpt:
{source_text}

CANDIDATE questions (JSON):
{candidates_json}
"""
