import { Icon } from "../../components/Icon";

/** One radio or checkbox card (legacy `opt`). */
export function Option({ type, name, value, title, desc, checked, disabled, onChange }: {
  type: "radio" | "checkbox";
  name: string;
  value: string;
  title: string;
  desc?: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="option">
      <input type={type} name={name} value={value} checked={checked} disabled={disabled}
        onChange={(e) => onChange(e.target.checked)} />
      <span className="mark"><Icon name="check" /></span>
      <span><strong>{title}</strong>{desc ? <span className="desc">{desc}</span> : null}</span>
    </label>
  );
}
