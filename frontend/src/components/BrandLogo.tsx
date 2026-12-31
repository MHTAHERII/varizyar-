interface BrandLogoProps {
  className?: string;
}

export function BrandLogo({ className = "h-10 w-10" }: BrandLogoProps) {
  return (
    <img
      src="/logo-3d.png"
      alt="لوگوی واریزیار"
      className={`select-none object-contain drop-shadow-[0_6px_12px_rgba(4,120,87,0.28)] ${className}`}
      draggable={false}
    />
  );
}
