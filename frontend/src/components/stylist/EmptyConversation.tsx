import { Sparkles } from "lucide-react";

import { SuggestionChip } from "./SuggestionChip";
import styles from "./EmptyConversation.module.css";

const prompts = [
  "What should I wear today?",
  "I have a business meeting.",
  "I need a summer outfit.",
  "Suggest something elegant.",
  "Build an outfit from my wardrobe.",
];

interface EmptyConversationProps {
  onPrompt: (prompt: string) => void;
}

export function EmptyConversation({ onPrompt }: EmptyConversationProps) {
  return (
    <section className={styles.empty}>
      <div className={styles.illustration} aria-hidden="true">
        <span className={styles.orbit} />
        <Sparkles size={34} />
        <span className={styles.line} />
      </div>
      <h2>Your personal stylist is ready</h2>
      <p>
        Ask for a mood, an occasion, a season, or a specific piece. Assortie will
        shape the edit around what is already in your wardrobe.
      </p>
      <div className={styles.prompts} aria-label="Suggested prompts">
        {prompts.map((prompt) => (
          <SuggestionChip key={prompt} onClick={onPrompt}>
            {prompt}
          </SuggestionChip>
        ))}
      </div>
    </section>
  );
}
