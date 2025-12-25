import os
import json
import re
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

# --------------------------------------------------
# Load environment variables
# --------------------------------------------------
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env")

# --------------------------------------------------
# OpenAI client
# --------------------------------------------------
client = OpenAI(api_key=OPENAI_API_KEY)

MODEL = "gpt-4o-mini"

# Formbricks question type mapping
QUESTION_TYPE_MAP = {
    "text": "openText",
    "rating": "rating",
    "nps": "nps",
    "choice": "multipleChoiceSingle"
}


# --------------------------------------------------
# Main entry
# --------------------------------------------------
def generate():
    print("Generating realistic Formbricks data using LLM...")

    output_dir = Path("data/generated")
    output_dir.mkdir(parents=True, exist_ok=True)

    users = generate_users()
    surveys = generate_surveys()
    responses = generate_responses(surveys)

    write_json(output_dir / "users.json", users)
    write_json(output_dir / "surveys.json", surveys)
    write_json(output_dir / "responses.json", responses)

    print(f"✔ Generated {len(users)} users")
    print(f"✔ Generated {len(surveys)} surveys")
    print(f"✔ Generated {len(responses)} responses")
    print(f"✔ Data saved to {output_dir}")


# --------------------------------------------------
# Users (using LLM for realistic names and emails)
# --------------------------------------------------
def generate_users():
    prompt = """Generate exactly 10 realistic user profiles as a JSON array. Each user should have:
- A realistic first and last name
- A professional email address matching the name
- A role (either "OWNER" or "MANAGER")

Requirements:
- First user must have role "OWNER"
- Remaining 9 users must have role "MANAGER"
- Use diverse, professional names
- Emails should be in format: firstname.lastname@example.com or similar

Output ONLY valid JSON array, no markdown, no explanations.

Format:
[
  {
    "name": "John Smith",
    "email": "john.smith@example.com",
    "role": "OWNER"
  },
  ...
]"""

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You generate realistic professional user data."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.8
        )

        content = response.choices[0].message.content.strip()
        # Remove markdown code blocks if present
        content = re.sub(r'```json\s*', '', content)
        content = re.sub(r'```\s*', '', content)
        content = content.strip()
        
        users = json.loads(content)
        
        # Ensure first user is OWNER, rest are MANAGER
        users[0]["role"] = "OWNER"
        for user in users[1:]:
            user["role"] = "MANAGER"
            
        return users
    except Exception as e:
        print(f"Warning: LLM user generation failed, using fallback: {e}")
        # Fallback to deterministic users
        return [
            {"name": "John Smith", "email": "john.smith@example.com", "role": "OWNER"}
        ] + [
            {"name": f"User {i}", "email": f"user{i}@example.com", "role": "MANAGER"}
            for i in range(2, 11)
        ]


# --------------------------------------------------
# Surveys (LLM-powered with Formbricks question types)
# --------------------------------------------------
def generate_surveys():
    prompt = """Generate exactly 5 realistic SaaS product surveys as a JSON array. Each survey should have:
- A descriptive title (e.g., "Customer Satisfaction Survey", "Product Feedback", "Feature Request")
- 2-4 realistic questions

Question types to use:
- "openText": For open-ended text questions
- "rating": For rating questions (1-5 scale), include "scale": 5
- "nps": For Net Promoter Score questions (0-10 scale)
- "multipleChoiceSingle": For single-choice questions, include "options" array with 3-5 options

Each question must have:
- "type": One of the types above
- "headline": The question text
- "required": true
- If type is "rating": "scale": 5
- If type is "multipleChoiceSingle": "options": ["Option 1", "Option 2", ...]

Make the surveys realistic for a SaaS product (customer satisfaction, product feedback, feature requests, onboarding experience, etc.).

Output ONLY valid JSON array, no markdown, no explanations.

Format:
[
  {
    "name": "Customer Satisfaction Survey",
    "questions": [
      {
        "type": "rating",
        "headline": "How satisfied are you with our product?",
        "required": true,
        "scale": 5
      },
      {
        "type": "openText",
        "headline": "What do you like most about our product?",
        "required": true
      }
    ]
  },
  ...
]"""

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You generate realistic product survey data in JSON format. Always return a valid JSON array."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7
        )

        content = response.choices[0].message.content.strip()
        # Remove markdown code blocks if present
        content = re.sub(r'```json\s*', '', content)
        content = re.sub(r'```\s*', '', content)
        content = content.strip()
        
        # Try to parse as JSON object first (some models wrap in object)
        parsed = json.loads(content)
        if isinstance(parsed, dict) and "surveys" in parsed:
            surveys = parsed["surveys"]
        elif isinstance(parsed, list):
            surveys = parsed
        else:
            # Try to extract array from object
            surveys = list(parsed.values())[0] if parsed else []
        
        # Ensure we have exactly 5 surveys
        if len(surveys) < 5:
            print(f"Warning: Generated {len(surveys)} surveys, expected 5")
        
        return surveys[:5]  # Take first 5
    except json.JSONDecodeError as e:
        print(f"Error parsing survey JSON: {e}")
        print(f"Response content: {content[:500]}")
        raise
    except Exception as e:
        print(f"Error generating surveys: {e}")
        raise


# --------------------------------------------------
# Responses (LLM-powered, aligned with survey questions)
# --------------------------------------------------
def generate_responses(surveys):
    responses = []
    
    for survey in surveys:
        # Create a prompt for generating realistic responses to this survey
        questions_text = "\n".join([
            f"- {q.get('headline', q.get('text', 'Question'))} (Type: {q.get('type', 'unknown')})"
            for q in survey.get("questions", [])
        ])
        
        prompt = f"""Generate a realistic survey response for the following survey:

Survey: {survey.get('name', survey.get('title', 'Survey'))}

Questions:
{questions_text}

Generate a JSON object with an "answers" array containing realistic responses to each question in order.
- For "openText" questions: provide a thoughtful, realistic text response (2-3 sentences)
- For "rating" questions: provide a number between 1-5 (use realistic values like 3, 4, or 5)
- For "nps" questions: provide a number between 0-10 (use realistic values like 7, 8, or 9)
- For "multipleChoiceSingle" questions: provide one of the option strings exactly as it appears

Output ONLY valid JSON, no markdown, no explanations.

Format:
{{
  "answers": ["response1", 4, 8, "Option 1"]
}}"""

        try:
            response_obj = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": "You generate realistic survey responses."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.8,
                response_format={"type": "json_object"}
            )

            content = response_obj.choices[0].message.content.strip()
            # Remove markdown code blocks if present
            content = re.sub(r'```json\s*', '', content)
            content = re.sub(r'```\s*', '', content)
            content = content.strip()
            
            response_data = json.loads(content)
            answers = response_data.get("answers", [])
            
            # Validate answer count matches question count
            question_count = len(survey.get("questions", []))
            if len(answers) != question_count:
                print(f"Warning: Survey '{survey.get('name')}' has {question_count} questions but {len(answers)} answers")
                # Pad or trim as needed
                if len(answers) < question_count:
                    # Generate fallback answers
                    for i, q in enumerate(survey.get("questions", [])[len(answers):]):
                        q_type = q.get("type", "openText")
                        if q_type == "rating":
                            answers.append(4)
                        elif q_type == "nps":
                            answers.append(8)
                        elif q_type == "multipleChoiceSingle":
                            options = q.get("options", [])
                            answers.append(options[0] if options else "Option 1")
                        else:
                            answers.append("The experience has been positive overall.")
                else:
                    answers = answers[:question_count]
            
            responses.append({
                "survey_name": survey.get("name", survey.get("title", "")),
                "answers": answers
            })
        except Exception as e:
            print(f"Warning: Failed to generate LLM response for survey '{survey.get('name')}': {e}")
            # Fallback to simple responses
            answers = []
            for q in survey.get("questions", []):
                q_type = q.get("type", "openText")
                if q_type == "rating":
                    answers.append(4)
                elif q_type == "nps":
                    answers.append(8)
                elif q_type == "multipleChoiceSingle":
                    options = q.get("options", [])
                    answers.append(options[0] if options else "Option 1")
                else:
                    answers.append("The experience has been positive overall.")
            
            responses.append({
                "survey_name": survey.get("name", survey.get("title", "")),
                "answers": answers
            })
    
    return responses


# --------------------------------------------------
# Utility
# --------------------------------------------------
def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
