import { Sparkle, type LucideIcon } from "lucide-react";

interface CardArtProps {
  icon: LucideIcon;
  badge: LucideIcon | string;
}

export function CardArt({ icon: Icon, badge: Badge }: CardArtProps) {
  return (
    <div className="feature-art" aria-hidden="true">
      <div className="feature-emblem">
        <Icon size={38} strokeWidth={1.7} />
        <span>{typeof Badge === "string" ? Badge : <Badge size={19} strokeWidth={2.5} />}</span>
      </div>
      <Sparkle className="absolute left-3 top-4 size-4 fill-current" />
      <Sparkle className="absolute bottom-5 right-2 size-3 fill-current" />
    </div>
  );
}
