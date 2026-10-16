export function DataError({ message }: { message: string }) {
  return (
    <p role="alert" className="rounded border border-red-200 bg-red-50 p-4">
      {message}
    </p>
  );
}

export function Empty({
  children = "Sin datos disponibles.",
}: {
  children?: React.ReactNode;
}) {
  return <p className="py-4 text-slate-600">{children}</p>;
}

export function Table({
  children,
  caption,
}: {
  children: React.ReactNode;
  caption: string;
}) {
  return (
    <div className="overflow-x-auto rounded border border-slate-200 bg-white">
      <table>
        <caption className="sr-only">{caption}</caption>
        {children}
      </table>
    </div>
  );
}

export const value = (input: number | string | null | undefined) =>
  input ?? "—";
