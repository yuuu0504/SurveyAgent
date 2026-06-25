from dotenv import load_dotenv

from agent import SurveyAgent

load_dotenv()


def main() -> None:
    """啟動 CLI 對話介面，讓使用者可逐步填寫問卷。"""
    print("歡迎使用問卷 AI Agent")
    print("請依照提示依序回答問題。")
    print("可輸入 'exit' 離開，或 'reset' 重新開始一次填答。")

    try:
        agent = SurveyAgent()
    except Exception as exc:
        print(f"初始化失敗：{exc}")
        return

    prompt = agent.start_survey()
    print(prompt)

    while True:
        user_input = input("你：").strip()
        if user_input.lower() in {"exit", "quit"}:
            print("已離開問卷流程。")
            break

        if user_input.lower() == "reset":
            agent = SurveyAgent()
            print("已重新開始新的問卷流程。")
            print(agent.start_survey())
            continue

        response = agent.handle_user_input(user_input)
        print(f"Agent：{response}")
        if agent.state.completed:
            break


if __name__ == "__main__":
    main()
