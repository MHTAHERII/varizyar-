import Image from "next/image";
import { Landmark } from "lucide-react";

// snapp-store/iranian-banks-react-icons @ e3c68fc (see public/banks/LICENSE.txt)
const logos: Record<string, string> = {
  "ملی": "melli",
  "ملت": "mellat",
  "صادرات": "saderat",
  "تجارت": "tejarat",
  "سپه": "sepah",
  "پاسارگاد": "pasargad",
  "سامان": "saman",
  "پارسیان": "parsian",
  "کشاورزی": "keshavarzi",
  "مسکن": "maskan",
  "رفاه": "refah",
  "شهر": "shahr",
  "آینده": "ayandeh",
  "اقتصاد نوین": "eghtesad-novin",
  "کارآفرین": "karafarin",
  "بلوبانک (سامان)": "blu-bank",
  "پست بانک": "post",
  "توسعه تعاون": "tosee-taavon",
  "ایران زمین": "iran-zamin",
  "مهر ایران": "mehr-iran",
  "رسالت": "resalat",
  "گردشگری": "gardeshgari",
  "مرکزی": "markazi",
  "توسعه صادرات": "tosee-saderat",
  "صنعت و معدن": "sanat-madan",
  "خاورمیانه": "khavar-mianeh",
  "دی": "dey",
  "حکمت ایرانیان": "sepah-merged-hekmat",
  "موسسه اعتباری توسعه": "tosee",
  "ملی ایران": "melli",
  "صادرات ایران": "saderat",
  "بلوبانک": "blu-bank",
};

export function bankKey(bank: string) {
  const name = bank.trim().replace(/^بانک\s+/, "").replace(/ي/g, "ی").replace(/ك/g, "ک");
  return Object.hasOwn(logos, name) ? logos[name] : undefined;
}

export function bankLogoUrl(bank: string) {
  const key = bankKey(bank);
  return key ? `/banks/${key}.svg` : undefined;
}

export function BankLogo({ bank, size = 22 }: { bank: string; size?: number }) {
  const src = bankLogoUrl(bank);
  return src ? (
    <Image src={src} width={size} height={size} alt="" unoptimized className="inline-block shrink-0 align-middle object-contain" />
  ) : (
    <Landmark size={size} aria-hidden="true" className="inline-block shrink-0 align-middle" />
  );
}
