/** One loading block. `height` in px (or any CSS length). */
export function Skeleton({ height, style }: { height?: number | string; style?: React.CSSProperties }) {
  return <div className="skeleton" aria-hidden="true" style={{ ...(height !== undefined ? { height } : null), ...style }} />;
}

/** A grid's worth of product-card skeletons (legacy skeletonCards). */
export function SkeletonCards({ count = 8 }: { count?: number }) {
  return (
    <>
      {Array.from({ length: count }, (_, i) => <Skeleton key={i} height={360} />)}
    </>
  );
}
