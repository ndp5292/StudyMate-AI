
import time
from agents.teaching_agent import teaching_agent


def main():

    print("=" * 60)
    print("STUDYMATE AI")
    print("Multi-Agent Intelligent Learning System")
    print("CMPSC 448 | Penn State | Fall 2026")
    print("=" * 60)

    topic = input("\nEnter a study topic: ").strip()

    if not topic:
        print("Error: Please enter a valid topic.")
        return

    levels = {
        "1": "Beginner",
        "2": "Intermediate",
        "3": "Advanced"
    }

    print("\nSelect your learning level:")
    print("1. Beginner")
    print("2. Intermediate")
    print("3. Advanced")

    choice = input("\nEnter your choice (1-3): ").strip()

    if choice not in levels:
        print("Error: Invalid learning level.")
        return

    level = levels[choice]

    try:

        start_time = time.perf_counter()

        print("\n[Teaching Agent] Generating study guide...")

        lesson = teaching_agent(topic, level)

        if not lesson:
            raise ValueError("Empty response received.")

        duration = time.perf_counter() - start_time

        print("\n" + "=" * 60)
        print("GENERATED STUDY GUIDE")
        print("=" * 60)

        print(lesson)

        print("\n" + "=" * 60)
        print("SESSION SUMMARY")
        print("=" * 60)

        print(f"Topic: {topic}")
        print(f"Learning Level: {level}")
        print(f"Agents Executed: 1")
        print(f"Execution Time: {duration:.2f} seconds")
        print("Status: Successfully completed")

    except Exception as error:

        print(f"\nExecution failed: {error}")


if __name__ == "__main__":
    main()
