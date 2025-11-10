import json
import io
import pandas as pd
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_core import CancellationToken
from Model.AzureOpenAIModel import model_client

app = FastAPI()
templates = Jinja2Templates(directory="templates")

class TestCaseRequest(BaseModel):
    user_story: str
    acceptance_criteria: str

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/generate-testcases")
async def generate_testcases(request: TestCaseRequest):
    agent = AssistantAgent(
        name="bva_agent",
        model_client=model_client,
        system_message="""
        You are a software testing assistant. Given a user story and acceptance criteria, generate boundary value test cases.
        Include minimum, maximum, just below minimum, just above maximum, and just above minimum values.
        For each test case, provide:
        - TestCaseID
        - Description
        - Steps
        - TestData
        - ExpectedResult
        Return the output in pure JSON format without markdown or extra text.
        """
    )

    prompt = f"User Story: {request.user_story}\nAcceptance Criteria: {request.acceptance_criteria}"
    response = await agent.on_messages(
        messages=[TextMessage(content=prompt, source="user")],
        cancellation_token=CancellationToken()
    )

    raw_content = response.chat_message.content.strip()
    print("DEBUG: Raw model output:", raw_content)  # Debug log

    # Remove markdown fences if present
    if raw_content.startswith("```"):
        raw_content = raw_content.split("```")[-2].replace("json", "").strip()

    try:
        test_cases = json.loads(raw_content)
    except json.JSONDecodeError:
        print("DEBUG: JSON parsing failed")
        test_cases = []

    return {"test_cases": test_cases}

@app.post("/download-excel")
async def download_excel(user_story: str = Form(...), test_cases: str = Form(...)):
    test_cases = json.loads(test_cases)

    # Sort test cases by age
    test_cases.sort(key=lambda tc: tc["TestData"].get("age", 0))

    rows = []
    for tc in test_cases:
        age = tc["TestData"].get("age", "")
        expected_main = tc["ExpectedResult"]

        # Define step mappings
        step_descriptions = [
            f"Select a ticket for a cinema-goer aged {age} years",
            "Proceed to checkout",
            "Verify final price calculation",
            "Confirm purchase",
            "Check age verification process"
        ]
        test_data_map = [age, "Checkout", "Calculate", "Confirm", "Verify"]
        expected_results_map = [
            expected_main,
            "Discount reflected in total price" if "discount" in expected_main.lower() else "Full price reflected",
            "Price includes discount" if "discount" in expected_main.lower() else "Price excludes discount",
            "Purchase successful with discount" if "discount" in expected_main.lower() else "Purchase successful without discount",
            "Age validated"
        ]

        for i in range(len(step_descriptions)):
            rows.append({
                "User Story": user_story if i == 0 else "",
                "Test Case ID": tc["TestCaseID"] if i == 0 else "",
                "Description": tc["Description"] if i == 0 else "",
                "Step": i + 1,
                "Step Description": step_descriptions[i],
                "Test Data": test_data_map[i],
                "Expected Results": expected_results_map[i]
            })

        # Add a blank row after each test case
        rows.append({
            "User Story": "",
            "Test Case ID": "",
            "Description": "",
            "Step": "",
            "Step Description": "",
            "Test Data": "",
            "Expected Results": ""
        })

    # Create DataFrame
    df = pd.DataFrame(rows)

    # Save Excel in memory with formatting
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="TestCases")

        # Auto-adjust column widths and bold headers
        workbook = writer.book
        worksheet = writer.sheets["TestCases"]
        for col in worksheet.columns:
            max_length = max(len(str(cell.value)) if cell.value else 0 for cell in col)
            worksheet.column_dimensions[col[0].column_letter].width = max_length + 2
        for cell in worksheet[1]:
            cell.font = cell.font.copy(bold=True)

    output.seek(0)

    return StreamingResponse(output, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": "attachment; filename=TestCases.xlsx"})
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)