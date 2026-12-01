import { score, type Evaluation } from "./api";
import { Tags } from "./ui";

export function Feedback({ evaluation }: { evaluation: Evaluation }) {
  return (
    <div className="stack compact">
      <p className="metric">{score(evaluation.score)}</p>
      {(
        [
          ["Strengths", evaluation.strengths],
          ["Areas for improvement", evaluation.weaknesses],
          ["Missing concepts", evaluation.missing_concepts],
          ["Factual corrections", evaluation.factual_corrections],
          ["Recommendations", evaluation.recommendations],
        ] as const
      ).map(([label, values]) => (
        <div key={label}>
          <h3>{label}</h3>
          <Tags items={values} />
        </div>
      ))}
      <h3>Clarity and relevance</h3>
      <p className="preserve">{evaluation.clarity_and_relevance}</p>
      <h3>Improved answer</h3>
      <p className="preserve">{evaluation.improved_answer}</p>
    </div>
  );
}
