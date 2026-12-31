import Image from "next/image";

import logo from "@/app/icon.png";

export function BrandLogo({ size = 40 }: { size?: number }) {
  return (
    <Image
      src={logo}
      width={size}
      height={size}
      alt=""
      unoptimized
      draggable={false}
      className="shrink-0 select-none drop-shadow-sm"
    />
  );
}
