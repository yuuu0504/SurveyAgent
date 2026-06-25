import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError, conint, constr

from sheets_service import submit_to_google_sheet

load_dotenv()


class SurveyData(BaseModel):
    """問卷資料結構，使用 Pydantic 做欄位驗證。"""

    model_config = ConfigDict(extra="forbid")

    name: constr(min_length=1) = Field(description="使用者姓名")
    frequency: Literal["每天", "每週", "偶爾"] = Field(description="使用頻率，只能是每天、每週或偶爾")
    satisfaction: conint(ge=1, le=5) = Field(description="滿意度，1 到 5 的整數")
    feedback: constr(min_length=1) = Field(description="建議回饋")


@dataclass
class SurveyConversationState:
    """保存問卷對話狀態與已收集的欄位。"""

    answers: Dict[str, Any] = field(default_factory=dict)
    history: List[Dict[str, str]] = field(default_factory=list)
    completed: bool = False

    def get_next_field(self) -> Optional[str]:
        field_order = ["name", "frequency", "satisfaction", "feedback"]
        for field_name in field_order:
            if field_name not in self.answers:
                return field_name
        return None

    def is_complete(self) -> bool:
        return self.get_next_field() is None


class SurveyAgent:
    """負責引導多輪問卷對話，並在收集完畢後呼叫 Google Sheets 寫入。"""

    def __init__(self, model: Optional[str] = None) -> None:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        base_url = os.getenv("OPENAI_BASE_URL", "").strip() or None
        self.model = model or os.getenv("MODEL_NAME", "gpt-4o-mini")
        self.client = None

        if api_key:
            self.client = OpenAI(api_key=api_key, base_url=base_url)

        self.state = SurveyConversationState()
        self.system_prompt = (
            "你是一個負責收集問卷資料的 AI Agent。"
            "你的任務是依序引導使用者回答以下欄位，且每次只能詢問一個問題："
            "1. 姓名 2. 使用頻率（只能是『每天』、『每週』或『偶爾』）"
            "3. 滿意度（只能是 1 到 5 的整數）4. 建議回饋。"
            "規則：請保持友善、簡潔，並在收到使用者輸入後做驗證。"
            "若內容無效，請簡短說明並重新問同一個欄位。"
        )
        self.field_labels = {
            "name": "姓名",
            "frequency": "使用頻率",
            "satisfaction": "滿意度",
            "feedback": "建議回饋",
        }

    def start_survey(self) -> str:
        """開始問卷流程，回傳第一個問題。"""
        return self._ask_next_question()

    def handle_user_input(self, user_input: str) -> str:
        """處理單輪使用者輸入，更新狀態並回傳下一個提示。"""
        if self.state.completed:
            return "這次問卷已完成，請重新啟動流程。"

        field_name = self.state.get_next_field()
        if field_name is None:
            return self._submit_completed_survey()

        normalized_value = self._validate_and_normalize(field_name, user_input)
        if normalized_value is None:
            return self._build_validation_error_message(field_name)

        self.state.answers[field_name] = normalized_value
        self.state.history.append({"role": "user", "content": user_input})

        if self.state.is_complete():
            return self._submit_completed_survey()

        return self._ask_next_question()

    def _validate_and_normalize(self, field_name: str, raw_value: str) -> Optional[Any]:
        """根據欄位要求驗證並正規化輸入。"""
        value = raw_value.strip()
        if field_name == "name":
            return value if value else None
        if field_name == "frequency":
            normalized = value.replace(" ", "")
            if normalized in {"每天", "每週", "偶爾"}:
                return normalized
            return None
        if field_name == "satisfaction":
            try:
                number = int(value)
            except ValueError:
                return None
            return number if 1 <= number <= 5 else None
        if field_name == "feedback":
            return value if value else None
        return None

    def _build_validation_error_message(self, field_name: str) -> str:
        """建立欄位驗證失敗的提示訊息。"""
        if field_name == "frequency":
            return "使用頻率只能填寫『每天』、『每週』或『偶爾』，請重新輸入。"
        if field_name == "satisfaction":
            return "滿意度必須是 1 到 5 的整數，請重新輸入。"
        if field_name == "name":
            return "姓名不能為空，請輸入您的姓名。"
        return "輸入內容無效，請重新輸入。"

    def _ask_next_question(self) -> str:
        """根據目前狀態生成下一個自然問題。"""
        next_field = self.state.get_next_field()
        if next_field is None:
            return self._submit_completed_survey()

        base_prompt = self._build_base_question(next_field)
        prompt_text = base_prompt

        if self.client is not None:
            try:
                completion = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.system_prompt},
                        {
                            "role": "user",
                            "content": (
                                f"目前已收集的欄位：{self._summarize_answers()}。"
                                f"請用繁體中文、友善且簡短的方式，詢問下一個問題：{base_prompt}"
                            ),
                        },
                    ],
                )
                prompt_text = completion.choices[0].message.content.strip() or base_prompt
            except Exception:
                prompt_text = base_prompt

        self.state.history.append({"role": "assistant", "content": prompt_text})
        return prompt_text

    def _build_base_question(self, field_name: str) -> str:
        """建立基礎問題字串。"""
        if field_name == "name":
            return "請輸入您的姓名。"
        if field_name == "frequency":
            return "請輸入您的使用頻率（每天 / 每週 / 偶爾）。"
        if field_name == "satisfaction":
            return "請輸入您的滿意度（1 到 5 的整數）。"
        return "請輸入您的建議回饋。"

    def _summarize_answers(self) -> str:
        if not self.state.answers:
            return "尚未開始填寫"
        return ", ".join(f"{self.field_labels[key]}={value}" for key, value in self.state.answers.items())

    def _submit_completed_survey(self) -> str:
        """將完整問卷提交到 Google Sheets，並在 API 配額超額時改用降級流程。"""
        if self.state.completed:
            return "問卷已成功提交。"

        try:
            validated_data = SurveyData(**self.state.answers).model_dump()
        except ValidationError as exc:
            return f"資料驗證失敗：{exc}"

        try:
            payload = validated_data
            if self.client is not None:
                tool_definition = {
                    "type": "function",
                    "function": {
                        "name": "submit_survey_result",
                        "description": "將完整問卷資料寫入 Google Sheets",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "data": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "frequency": {"type": "string"},
                                        "satisfaction": {"type": "integer"},
                                        "feedback": {"type": "string"},
                                    },
                                    "required": ["name", "frequency", "satisfaction", "feedback"],
                                }
                            },
                            "required": ["data"],
                        },
                    },
                }
                completion = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.system_prompt},
                        {
                            "role": "user",
                            "content": (
                                "所有欄位已收集完成，請立即提交資料。"
                                f"資料內容：{json.dumps(validated_data, ensure_ascii=False)}"
                            ),
                        },
                    ],
                    tools=[tool_definition],
                    tool_choice="auto",
                )
                message = completion.choices[0].message
                if getattr(message, "tool_calls", None):
                    tool_call = message.tool_calls[0]
                    arguments = json.loads(tool_call.function.arguments)
                    payload = arguments.get("data", validated_data)

            result = submit_survey_result(payload)
            self.state.completed = True
            return (
                "感謝您的填答！問卷資料已成功提交至 Google Sheets。"
                f"（結果：{result['status']}）"
            )
        except Exception as exc:
            try:
                result = submit_survey_result(validated_data)
                self.state.completed = True
                return (
                    "感謝您的填答！問卷資料已成功提交至 Google Sheets。"
                    f"（結果：{result['status']}，已啟用降級提交）"
                )
            except Exception as fallback_exc:
                return f"提交資料時發生錯誤：{exc}；降級提交亦失敗：{fallback_exc}"


def submit_survey_result(data: Dict[str, Any]) -> Dict[str, Any]:
    """工具函式：將問卷資料寫入 Google Sheets。"""
    return submit_to_google_sheet(data)
