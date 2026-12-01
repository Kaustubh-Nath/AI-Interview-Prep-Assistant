import { useQuery } from "@tanstack/react-query";
import {
  useId,
  useRef,
  type ReactNode,
  type ButtonHTMLAttributes,
} from "react";
import {
  AlertCircle,
  AudioLines,
  ArrowRight,
  LoaderCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "./api";

export function useData<T>(path: string, enabled = true) {
  return useQuery({
    queryKey: [path],
    enabled,
    queryFn: ({ signal }) => api<T>(path, "GET", undefined, signal),
  });
}
export function Button({
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={"button " + className} {...props} />;
}
export function ActionLink({
  to,
  children,
  secondary = false,
}: {
  to: string;
  children: ReactNode;
  secondary?: boolean;
}) {
  return (
    <Link className={"button " + (secondary ? "secondary" : "")} to={to}>
      {children}
      <ArrowRight size={17} />
    </Link>
  );
}
export function Heading({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}
export function Card({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={"card " + className}>
      {title && <h2>{title}</h2>}
      {children}
    </section>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children}
    </div>
  );
}
export function ErrorNotice({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  if (!error) return null;
  return (
    <div role="alert" className="notice error">
      <AlertCircle size={18} />
      <span>
        {error instanceof Error ? error.message : "Something went wrong."}
      </span>
      {retry && (
        <Button className="secondary" onClick={retry}>
          Retry
        </Button>
      )}
    </div>
  );
}
export function Loading({ label = "Loading workspace…" }: { label?: string }) {
  return (
    <div className="loading" role="status">
      <LoaderCircle size={17} />
      {label}
    </div>
  );
}
export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
export function Select({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (value: string) => void;
  options: readonly string[];
}) {
  return (
    <select value={value} onChange={(event) => onChange(event.target.value)}>
      {options.map((option) => (
        <option key={option}>{option}</option>
      ))}
    </select>
  );
}
export function Tags({
  items,
  empty = "None listed",
}: {
  items: readonly string[];
  empty?: string;
}) {
  return items.length ? (
    <ul className="tags">
      {items.map((item, i) => (
        <li key={item + i}>{item}</li>
      ))}
    </ul>
  ) : (
    <p className="muted">{empty}</p>
  );
}
export function Confirm({
  label,
  title,
  children,
  onConfirm,
  busy = false,
}: {
  label: string;
  title: string;
  children: ReactNode;
  onConfirm: () => void;
  busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const heading = useId();
  return (
    <>
      <Button
        type="button"
        className="danger secondary"
        disabled={busy}
        onClick={() => ref.current?.showModal()}
      >
        {label}
      </Button>
      <dialog ref={ref} aria-labelledby={heading}>
        <h2 id={heading}>{title}</h2>
        <div>{children}</div>
        <div className="actions">
          <Button
            type="button"
            className="secondary"
            onClick={() => ref.current?.close()}
            autoFocus
          >
            Cancel
          </Button>
          <Button
            type="button"
            className="danger"
            onClick={() => {
              ref.current?.close();
              onConfirm();
            }}
          >
            Confirm
          </Button>
        </div>
      </dialog>
    </>
  );
}

export function Brand({ to = "/" }: { to?: string }) {
  return (
    <Link className="brand" to={to}>
      <AudioLines aria-hidden="true" />
      InterviewAI
    </Link>
  );
}
