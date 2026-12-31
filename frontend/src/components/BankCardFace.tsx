import type { CSSProperties } from "react";
import type { CardSummary } from "@/lib/types";
import { formatCardNumberGrouped } from "@/lib/format";
import { BankLogo, bankKey } from "./BankLogo";

// Dark face and metallic highlight inspired by each issuer's logo.
const palettes: Record<string, [string, string]> = {
  melli: ["#751626", "#ffbe38"],
  mellat: ["#990922", "#ff5047"],
  saderat: ["#201d59", "#7772de"],
  tejarat: ["#162d71", "#598ced"],
  sepah: ["#313338", "#ff781e"],
  pasargad: ["#242221", "#fecc09"],
  saman: ["#004584", "#00c5fa"],
  parsian: ["#542c25", "#da9b6b"],
  keshavarzi: ["#22392c", "#e5bd51"],
  maskan: ["#902c09", "#ff823a"],
  refah: ["#102d68", "#408bc4"],
  shahr: ["#8b121e", "#ff6568"],
  ayandeh: ["#602316", "#d99d2a"],
  "eghtesad-novin": ["#493275", "#afaad4"],
  karafarin: ["#005850", "#0ed095"],
  "blu-bank": ["#143d9d", "#55b6ff"],
  post: ["#105632", "#5ccc7d"],
  "tosee-taavon": ["#15566a", "#51cce6"],
  "iran-zamin": ["#40227e", "#a68cf3"],
  "mehr-iran": ["#2b531a", "#9ede53"],
  resalat: ["#00526a", "#00d5ff"],
  gardeshgari: ["#851019", "#00a1bf"],
  markazi: ["#00194a", "#658ebd"],
  "tosee-saderat": ["#004a13", "#6db847"],
  "sanat-madan": ["#584426", "#d4b264"],
  "khavar-mianeh": ["#804000", "#ffac21"],
  dey: ["#00505d", "#00c9cf"],
  "sepah-merged-hekmat": ["#253d6c", "#7daada"],
  tosee: ["#6c2225", "#dc756a"],
};

export function BankCardFace({ card, number }: { card: CardSummary; number?: string }) {
  const [base, accent] = palettes[bankKey(card.bank) ?? ""] ?? ["#064e3b", "#34d399"];
  const digits = number ? formatCardNumberGrouped(number) : card.masked_card_number;
  return (
    <div className="bank-face" style={{ "--base": base, "--accent": accent } as CSSProperties}>
      <svg aria-hidden="true" className="absolute inset-0 -z-10 size-full" viewBox="0 0 400 250" preserveAspectRatio="none" fill="none">
        {Array.from({ length: 28 }, (_, i) => (
          <path key={i} stroke="var(--accent)" strokeOpacity=".36" strokeWidth=".7"
            d={`M-10 ${65 + i * 6} C140 ${300 - i * 3} 210 ${-88 + i * 10} 420 ${72 + i * 3}`} />
        ))}
      </svg>
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 font-bold">
          <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-white shadow-md">
            <BankLogo bank={card.bank} size={34} />
          </span>
          {card.bank.includes("بانک") || card.bank.startsWith("موسسه") ? card.bank : "بانک " + card.bank}
        </div>
        <span aria-hidden="true" className="bank-chip" />
      </div>
      <div className="text-center">
        <bdi dir="ltr" className="inline-block whitespace-pre font-mono font-bold">
          {digits.replaceAll("-", " ").replaceAll("*", "•")}
        </bdi>
      </div>
      <div className="flex items-end justify-between gap-3 text-sm font-bold">
        <div className="min-w-0 break-words">
          <div className="mb-1 text-xs font-normal">صاحب کارت</div>
          {card.holder_name}
        </div>
        {card.account_last4 && (
          <div className="shrink-0 text-left">
            <div className="mb-1 text-xs font-normal">حساب متصل</div>
            <bdi dir="ltr" className="inline-block font-mono">****{card.account_last4}</bdi>
          </div>
        )}
      </div>
    </div>
  );
}
