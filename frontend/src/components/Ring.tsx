/** Score ring. `value` is 0-100 (the number shown and the --v custom property). */
export function Ring({ value, size }: { value: number; size?: number }) {
  const style = { "--v": value, ...(size ? { "--size": `${size}px` } : null) } as React.CSSProperties;
  return (
    <div className="ring" style={style}>
      <div><b>{value}</b><small>match</small></div>
    </div>
  );
}
