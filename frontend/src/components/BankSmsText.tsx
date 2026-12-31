const maskedNumber = /((?:[0-9۰-۹٠-٩]{4}[- ]?)?\*{2,}(?:[- ]?\*{2,})*[- ]?[0-9۰-۹٠-٩]{4})/;

export function BankSmsText({ text }: { text: string }) {
  return text.split(maskedNumber).map((part, index) =>
    index % 2 === 0 ? part : (
      <bdi key={index} dir="ltr" className="inline-block">{part}</bdi>
    ),
  );
}
