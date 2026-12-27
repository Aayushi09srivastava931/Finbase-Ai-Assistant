const CATEGORIES = [
  {
    title: "Fixed deposits",
    detail: "Interest rates and maturity",
    question: "What is the minimum fixed deposit amount?",
  },
  {
    title: "UPI and payments",
    detail: "Limits and refunds",
    question: "What happens when a UPI payment fails after the amount is debited?",
  },
  {
    title: "Credit cards",
    detail: "Fees and rewards",
    question: "What are the annual fees and cashback benefits of the credit cards?",
  },
  {
    title: "Savings accounts",
    detail: "Interest and charges",
    question: "What is the savings account interest rate?",
  },
  {
    title: "Personal loans",
    detail: "EMI and foreclosure",
    question: "What are the foreclosure charges for a personal loan?",
  },
  {
    title: "KYC and security",
    detail: "Verification and fraud",
    question: "What documents are required for Video KYC?",
  },
];

export default function SuggestedQuestions({ onAsk }) {
  return (
    <section className="welcome">
      <h2>How can we help you?</h2>
      <p>Ask questions about FinBase financial products and services.</p>
      <div className="category-grid">
        {CATEGORIES.map((category) => (
          <button
            key={category.title}
            type="button"
            className="category-card"
            onClick={() => onAsk(category.question)}
          >
            <strong>{category.title}</strong>
            <span>{category.detail}</span>
            <em>{category.question}</em>
          </button>
        ))}
      </div>
    </section>
  );
}
