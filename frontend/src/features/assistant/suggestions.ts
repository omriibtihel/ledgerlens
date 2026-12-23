import type { Company } from "../../lib/api/types";
import { de } from "../../lib/format";

/** Questions proposées, construites à partir des sociétés réellement disponibles. */

function latestYear(company: Company): number | undefined {
  return company.fiscal_years.length ? Math.max(...company.fiscal_years) : undefined;
}

export function starterQuestions(companies: Company[]): string[] {
  const [a, b] = companies;
  if (!a) return ["Quelles sociétés sont disponibles ?", "Quels ratios sais-tu calculer ?"];
  const year = latestYear(a);
  const when = year ? ` en ${year}` : "";
  const questions = [`Quel est le résultat net ${de(a.code)}${when} ?`, `Quelle est la marge nette ${de(a.code)}${when} ?`];
  if (b) {
    const yb = latestYear(b);
    questions.push(`Quelle est la rentabilité des capitaux propres ${de(b.code)}${yb ? ` en ${yb}` : ""} ?`);
    questions.push(`Compare le total des actifs ${de(a.code)} et ${b.code}${when}.`);
  }
  questions.push(
    year ? `Comment ont évolué les revenus ${de(a.code)} entre ${year - 1} et ${year} ?` : `Comment ont évolué les revenus ${de(a.code)} ?`,
    `Que disent les notes ${de(a.code)} sur ses revenus ?`,
  );
  return questions;
}

const escapeRegExp = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Société citée dans une question (code ou nom), sinon la première disponible. */
export function companyIn(question: string, companies: Company[]): Company | undefined {
  const q = question.toLowerCase();
  return (
    companies.find((c) => new RegExp(`(^|[^\\w])${escapeRegExp(c.code.toLowerCase())}($|[^\\w])`).test(q)) ??
    companies.find((c) => q.includes(c.name.toLowerCase())) ??
    companies[0]
  );
}

/** Ce que l'assistant peut faire à la place d'un conseil d'investissement. */
export function alternativesAfterRefusal(question: string, companies: Company[]): string[] {
  const company = companyIn(question, companies);
  if (!company) return [];
  const year = latestYear(company);
  const code = de(company.code);
  return [
    `Présente les revenus et le résultat net ${code}${year ? ` en ${year}` : ""}.`,
    `Quelle est la rentabilité des capitaux propres ${code}${year ? ` en ${year}` : ""} ?`,
    // Formulé comme un ratio : la variation est calculée par le code (compute_ratio), pas par le modèle.
    `Quelle est la croissance du résultat net ${code}${year ? ` en ${year}` : ""} ?`,
  ];
}
