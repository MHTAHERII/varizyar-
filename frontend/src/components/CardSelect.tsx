import type { SelectHTMLAttributes } from "react";
import type { CardSummary } from "@/lib/types";
import { BankLogo, bankLogoUrl } from "./BankLogo";

type Props = SelectHTMLAttributes<HTMLSelectElement> & {
  cards: CardSummary[];
  showAccount?: boolean;
};

export function CardSelect({ cards, showAccount, children, ...props }: Props) {
  const selected = cards.find((card) => card.id === props.value);
  return (
    <div className="relative min-w-0">
      {selected && (
        <span className="pointer-events-none absolute inset-y-0 right-3 z-10 flex items-center">
          <BankLogo bank={selected.bank} />
        </span>
      )}
      <select {...props} className={`input-field card-select ${selected ? "pr-11" : ""}`}>
        {children}
        {cards.map((card) => {
          const logo = bankLogoUrl(card.bank);
          return (
            <option key={card.id} value={card.id} style={logo ? { backgroundImage: `url(${logo})` } : undefined}>
              بانک {card.bank} · کارت {"\u2066"}****{card.last4}{"\u2069"}
              {showAccount && card.account_last4 ? ` / حساب ${card.account_last4}` : ""}
            </option>
          );
        })}
      </select>
    </div>
  );
}
