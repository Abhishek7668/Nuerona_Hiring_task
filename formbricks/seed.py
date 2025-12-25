import os
import json
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.getenv("FORMBRICKS_BASE_URL", "http://localhost:3000")
API_KEY = os.getenv("FORMBRICKS_MANAGEMENT_API_KEY")
ENVIRONMENT_ID = os.getenv("FORMBRICKS_ENVIRONMENT_ID")

if not API_KEY:
    raise RuntimeError("FORMBRICKS_MANAGEMENT_API_KEY not set in .env file")

if not ENVIRONMENT_ID:
    raise RuntimeError("FORMBRICKS_ENVIRONMENT_ID not set in .env file")

HEADERS = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json",
    "X-Environment-Id": ENVIRONMENT_ID,
}

DATA_DIR = PROJECT_ROOT / "data" / "generated"


def seed():
    print("Seeding Formbricks instance via API...")
    
    # Check if Formbricks is accessible
    try:
        health_check = requests.get(f"{BASE_URL}/api/health", timeout=5)
        if health_check.status_code != 200:
            print(f"Warning: Formbricks health check returned {health_check.status_code}")
    except requests.exceptions.RequestException as e:
        print(f"Warning: Could not reach Formbricks at {BASE_URL}: {e}")
        print("Make sure Formbricks is running (python main.py formbricks up)")

    users_data = load_json("users.json")
    surveys_data = load_json("surveys.json")
    responses_data = load_json("responses.json")

    # Seed users first
    seed_users(users_data)
    
    # Then seed surveys (returns list of (survey_id, questions) tuples)
    survey_info = seed_surveys(surveys_data)
    
    # Finally seed responses
    seed_responses(survey_info, responses_data, surveys_data)

    print("[OK] Seeding completed successfully")


def load_json(filename):
    filepath = DATA_DIR / filename
    if not filepath.exists():
        raise FileNotFoundError(f"Data file not found: {filepath}. Run 'python main.py formbricks generate' first.")
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def seed_users(users):
    print("-> Creating users...")
    print("  Note: User creation via API may not be available. Users may need to be created manually in the Formbricks UI.")
    print("  Required: 10 users (1 Owner, 9 Managers) - see data/generated/users.json for the list.\n")
    
    created_count = 0
    skipped_count = 0
    
    for user in users:
        email = user.get("email")
        name = user.get("name", "User")
        role = user.get("role", "MANAGER")  # OWNER or MANAGER
        
        # Formbricks may use different endpoints for user creation
        # Try common patterns
        payload = {
            "email": email,
            "name": name,
            "role": role.upper(),
        }
        
        success = False
        try:
            # Try /api/v1/management/invites endpoint
            res = requests.post(
                f"{BASE_URL}/api/v1/management/invites",
                headers=HEADERS,
                json=payload,
                timeout=10
            )
            
            if res.status_code in (200, 201):
                created_count += 1
                print(f"  [OK] Created user: {email} ({role})")
                success = True
            elif res.status_code == 409:
                print(f"  [INFO] User already exists: {email}")
                created_count += 1
                success = True
            elif res.status_code == 404:
                # Endpoint doesn't exist, try alternative
                pass
            else:
                # Try alternative endpoint
                pass
            
            if not success:
                # Try /api/v1/management/members endpoint
                try:
                    res2 = requests.post(
                        f"{BASE_URL}/api/v1/management/members",
                        headers=HEADERS,
                        json=payload,
                        timeout=10
                    )
                    if res2.status_code in (200, 201):
                        created_count += 1
                        print(f"  [OK] Created user (via members): {email} ({role})")
                        success = True
                    elif res2.status_code == 409:
                        print(f"  [INFO] User already exists: {email}")
                        created_count += 1
                        success = True
                except Exception:
                    pass
                    
        except requests.exceptions.RequestException:
            pass
        
        if not success:
            skipped_count += 1
            # Don't print error for every user to avoid spam
            if skipped_count <= 3:  # Only show first few failures
                print(f"  [INFO] Skipped user {email} - API endpoint not available (create manually in UI)")
    
    if skipped_count > 3:
        print(f"  [INFO] ... and {skipped_count - 3} more users skipped")
    
    print(f"\n[OK] Processed {created_count}/{len(users)} users")
    if skipped_count > 0:
        print(f"  Note: {skipped_count} users need to be created manually in Formbricks UI")
        print(f"  User list saved in: data/generated/users.json")
    return created_count


def seed_surveys(surveys):
    print("-> Creating surveys...")
    
    # Try to fetch an existing survey to see the format
    try:
        print("  -> Fetching existing surveys to understand format...")
        list_res = requests.get(
            f"{BASE_URL}/api/v1/management/surveys",
            headers=HEADERS,
            params={"environmentId": ENVIRONMENT_ID},
            timeout=10
        )
        if list_res.status_code == 200:
            existing = list_res.json()
            surveys_list = existing.get("data", existing.get("surveys", []))
            if surveys_list:
                example_survey = surveys_list[0]
                example_id = example_survey.get("id")
                if example_id:
                    get_res = requests.get(
                        f"{BASE_URL}/api/v1/management/surveys/{example_id}",
                        headers=HEADERS,
                        timeout=10
                    )
                    if get_res.status_code == 200:
                        example_data = get_res.json()
                        example_questions = example_data.get("questions", [])
                        if example_questions:
                            print(f"  [OK] Found example survey with {len(example_questions)} questions")
                            print(f"  Example question structure:")
                            print(f"  {json.dumps(example_questions[0], indent=2)[:600]}")
    except Exception as e:
        print(f"  [INFO] Could not fetch example survey: {e}")
    
    survey_info = []  # Store (survey_id, questions) tuples
    
    for idx, survey in enumerate(surveys, start=1):
        survey_name = survey.get("name", survey.get("title", f"Survey {idx}"))
        
        # Map questions to Formbricks format based on actual API structure
        questions = []
        for q_idx, q in enumerate(survey.get("questions", []), start=1):
            q_type = map_question_type(q.get("type", "openText"))
            headline_text = q.get("headline", q.get("text", f"Question {q_idx}"))
            subheader_text = q.get("subheader", "")
            
            # Base question structure matching API response
            # subheader seems required even if empty based on API example
            question = {
                "headline": {
                    "default": headline_text
                },
                "subheader": {
                    "default": subheader_text if subheader_text else ""
                },
                "type": q_type,
                "required": q.get("required", True),
            }
            
            # Add type-specific fields based on question type
            if q_type == "openText":
                question["inputType"] = "text"
                question["placeholder"] = {
                    "default": "Type your answer here..."
                }
            elif q_type == "rating":
                scale = q.get("scale", 5)
                question["scale"] = scale
                question["range"] = scale  # Try adding range too
                question["lowLabel"] = {
                    "default": "Not satisfied"
                }
                question["highLabel"] = {
                    "default": "Very satisfied"
                }
            elif q_type in ["multipleChoiceSingle", "multipleChoiceMulti"]:
                options = q.get("options", [])
                if not options:
                    options = ["Option 1", "Option 2", "Option 3"]
                # Choices need id and label object - Formbricks will generate IDs
                question["choices"] = [
                    {
                        "label": {
                            "default": opt
                        }
                    }
                    for opt in options
                ]
                if q_type == "multipleChoiceMulti":
                    question["shuffleOption"] = "none"
            elif q_type == "nps":
                question["lowerLabel"] = {
                    "default": "Not likely"
                }
                question["upperLabel"] = {
                    "default": "Very likely"
                }
            
            questions.append(question)
        
        # Build payload matching actual Formbricks API structure
        payload = {
            "name": survey_name,
            "environmentId": ENVIRONMENT_ID,
            "type": "link",
            "status": "inProgress",
            "questions": questions,
            "welcomeCard": {
                "enabled": True,
                "headline": {
                    "default": f"Welcome to {survey_name}"
                },
                "html": {
                    "default": "<p>Thank you for taking the time to complete this survey.</p>"
                },
                "showResponseCount": False,
                "timeToFinish": False
            },
            "displayOption": "displayOnce"
        }
        
        try:
            # Debug: print full payload for first survey
            if idx == 1:
                print(f"  Debug: Full payload:")
                print(json.dumps(payload, indent=2))
                print(f"\n  Debug: First question structure:")
                if questions:
                    print(json.dumps(questions[0], indent=2))
            
            res = requests.post(
                f"{BASE_URL}/api/v1/management/surveys",
                headers=HEADERS,
                json=payload,
                timeout=10
            )
            
            # Handle response if we got here via the fallback path
            if 'res' in locals() and res.status_code not in (200, 201) and idx == 1:
                # Try with status field added
                print(f"  -> Trying with status field...")
                alt_payload = payload.copy()
                alt_payload["status"] = "draft"  # Try draft status
                
                res2 = requests.post(
                    f"{BASE_URL}/api/v1/management/surveys",
                    headers=HEADERS,
                    json=alt_payload,
                    timeout=10
                )
                if res2.status_code in (200, 201):
                    res = res2
                elif res.status_code == 400:
                    # Print more detailed error for debugging
                    try:
                        error_detail = res.json()
                        print(f"  Detailed error: {json.dumps(error_detail, indent=2)[:1000]}")
                    except:
                        pass
            
            if res.status_code in (200, 201):
                survey_data = res.json()
                survey_id = survey_data.get("id") or survey_data.get("data", {}).get("id")
                if survey_id:
                    # Fetch the created survey to get actual question IDs
                    try:
                        fetch_res = requests.get(
                            f"{BASE_URL}/api/v1/management/surveys/{survey_id}",
                            headers=HEADERS,
                            timeout=10
                        )
                        if fetch_res.status_code == 200:
                            fetched_survey = fetch_res.json()
                            # Extract questions with their IDs
                            created_questions = fetched_survey.get("questions", []) or fetched_survey.get("data", {}).get("questions", [])
                            survey_info.append((survey_id, created_questions))
                            print(f"  [OK] Created survey: {survey_name} (ID: {survey_id})")
                        else:
                            # Fallback: use our question IDs
                            survey_info.append((survey_id, questions))
                            print(f"  [OK] Created survey: {survey_name} (ID: {survey_id}) [could not fetch details]")
                    except Exception as e:
                        # Fallback: use our question IDs
                        survey_info.append((survey_id, questions))
                        print(f"  [OK] Created survey: {survey_name} (ID: {survey_id}) [could not fetch details: {e}]")
                else:
                    print(f"  [ERROR] Survey created but no ID returned: {survey_name}")
                    print(f"    Response: {res.text[:200]}")
            else:
                try:
                    error_data = res.json()
                    error_msg = json.dumps(error_data, indent=2)
                    print(f"  [ERROR] Failed to create survey '{survey_name}': {res.status_code}")
                    print(f"    Error details:\n{error_msg[:500]}")
                    # Print payload for debugging (first time only)
                    if idx == 1:
                        print(f"    Payload structure (first question):")
                        if questions:
                            print(f"    {json.dumps(questions[0], indent=4)[:400]}")
                except:
                    error_msg = res.text[:300]
                    print(f"  [ERROR] Failed to create survey '{survey_name}': {res.status_code}")
                    print(f"    Error: {error_msg}")
        except requests.exceptions.RequestException as e:
            print(f"  [ERROR] Error creating survey '{survey_name}': {e}")
    
    print(f"[OK] Created {len(survey_info)}/{len(surveys)} surveys")
    return survey_info


def map_question_type(type_str):
    """Map our question types to Formbricks API question types"""
    mapping = {
        "text": "openText",
        "openText": "openText",
        "rating": "rating",
        "nps": "nps",
        "choice": "multipleChoiceSingle",
        "multipleChoiceSingle": "multipleChoiceSingle",
        "multipleChoiceMulti": "multipleChoiceMulti",
    }
    return mapping.get(type_str.lower(), "openText")


def seed_responses(survey_info, responses_data, surveys_data):
    print("-> Submitting responses...")
    
    if len(survey_info) != len(responses_data):
        print(f"  Warning: Mismatch between surveys ({len(survey_info)}) and responses ({len(responses_data)})")
    
    submitted_count = 0
    
    for (survey_id, created_questions), response_data, survey in zip(survey_info, responses_data, surveys_data):
        answers = response_data.get("answers", [])
        original_questions = survey.get("questions", [])
        
        if len(answers) != len(created_questions) and len(answers) != len(original_questions):
            print(f"  Warning: Answer count ({len(answers)}) doesn't match question count")
        
        # Use the actual question IDs from the created survey
        # Format answers according to Formbricks Client API format
        formatted_responses = []
        min_count = min(len(answers), len(created_questions))
        
        for idx in range(min_count):
            created_q = created_questions[idx]
            question_id = created_q.get("id")
            answer = answers[idx]
            q_type = created_q.get("type", "openText")
            
            if not question_id:
                continue
            
            # Format answer based on question type
            if q_type == "openText":
                value = str(answer)
            elif q_type == "rating":
                value = int(answer) if isinstance(answer, (int, float)) else int(str(answer))
            elif q_type == "nps":
                value = int(answer) if isinstance(answer, (int, float)) else int(str(answer))
            elif q_type == "multipleChoiceSingle":
                # For choice questions, match by label or use the answer directly
                choices = created_q.get("choices", [])
                # Try to find matching choice ID
                choice_id = None
                for choice in choices:
                    if choice.get("label") == str(answer) or choice.get("id") == str(answer):
                        choice_id = choice.get("id")
                        break
                value = choice_id if choice_id else str(answer)
            else:
                value = str(answer)
            
            formatted_responses.append({
                "questionId": question_id,
                "value": value
            })
        
        # Submit response via Client API (no auth required)
        payload = {
            "responses": formatted_responses
        }
        
        try:
            # Client API endpoint - no auth headers needed
            res = requests.post(
                f"{BASE_URL}/api/v1/client/surveys/{survey_id}/responses",
                json=payload,
                timeout=10
            )
            
            if res.status_code in (200, 201):
                submitted_count += 1
                print(f"  [OK] Submitted response for survey ID: {survey_id}")
            else:
                print(f"  [ERROR] Failed to submit response for survey {survey_id}: {res.status_code}")
                print(f"    Error: {res.text[:200]}")
                # Try alternative format (simpler structure)
                try:
                    alt_payload = {
                        "responses": {r["questionId"]: r["value"] for r in formatted_responses}
                    }
                    alt_res = requests.post(
                        f"{BASE_URL}/api/v1/client/surveys/{survey_id}/responses",
                        json=alt_payload,
                        timeout=10
                    )
                    if alt_res.status_code in (200, 201):
                        submitted_count += 1
                        print(f"  [OK] Submitted response (alt format) for survey ID: {survey_id}")
                except:
                    pass
        except requests.exceptions.RequestException as e:
            print(f"  [ERROR] Error submitting response for survey {survey_id}: {e}")
    
    print(f"[OK] Submitted {submitted_count}/{len(survey_info)} responses")

