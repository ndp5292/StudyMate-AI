
from pipeline import run_pipeline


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

        result = run_pipeline(
            topic, level, on_step=lambda text: print(f"\n{text}"))
        final = result["final"]

        print("\n" + "=" * 60)
        print("GENERATED STUDY GUIDE")
        print("=" * 60)
        print(final["lesson"])

        for n, item in enumerate((final["quiz"] or {}).get("questions", []), 1):
            print(f"\nQ{n}. {item['question']}")
            for letter, option in zip("ABCD", item["options"]):
                print(f"  {letter}. {option}")

        print("\n" + "=" * 60)
        print("SESSION SUMMARY")
        print("=" * 60)
        print(f"Topic: {topic}")
        print(f"Learning Level: {level}")
        for name in ("original", "refined"):
            review = (result[name] or {}).get("evaluation")
            if review:
                print(f"{name.title()} score: {review['overall_score']}")
        print(f"API calls: {result['api_calls']}")
        print(f"Execution Time: {result['execution_time']:.2f} seconds")
        for problem in result["errors"]:
            print(f"Warning: {problem}")

    except Exception as error:

        print(f"\nExecution failed: {error}")


if __name__ == "__main__":
    main()
