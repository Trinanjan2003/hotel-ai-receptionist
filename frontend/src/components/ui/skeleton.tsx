import { cn } from "@/lib/utils";

function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-md bg-muted/60",
        "after:absolute after:inset-0 after:animate-shimmer after:animate-shimmer-bg after:content-['']",
        className,
      )}
      {...props}
    />
  );
}

export { Skeleton };
