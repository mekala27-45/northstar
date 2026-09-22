import { Dashboard } from "@/components/dashboard";
import { routes } from "@/lib/types";
export function generateStaticParams() {
  return routes.map((slug) => ({ slug }));
}
export const dynamicParams = false;
export default async function Page({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  return <Dashboard slug={(await params).slug} />;
}
