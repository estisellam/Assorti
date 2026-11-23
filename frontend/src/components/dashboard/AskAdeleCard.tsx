import { ArrowRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./AskAdeleCard.module.css";

const suggestions = ["Dinner on Friday", "A weekend in Paris"];

export function AskAdeleCard() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState("");

  function ask(prompt: string): void {
    const message = prompt.trim();
    if (!message) {
      return;
    }
    navigate(routes.stylist, { state: { prefill: message } });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    ask(draft);
  }

  return (
    <section className={styles.card} aria-label="Ask Adèle">
      <h2>Ask Adèle</h2>

      <form className={styles.form} onSubmit={handleSubmit}>
        <label>
          <span className="srOnly">What should I wear to...</span>
          <input
            onChange={(event) => setDraft(event.target.value)}
            placeholder="What should I wear to..."
            value={draft}
          />
        </label>
        <button aria-label="Ask Adèle" disabled={!draft.trim()} type="submit">
          <ArrowRight aria-hidden="true" size={16} />
        </button>
      </form>

      <div className={styles.suggestions}>
        {suggestions.map((suggestion) => (
          <button
            className={styles.chip}
            key={suggestion}
            onClick={() => ask(suggestion)}
            type="button"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </section>
  );
}
