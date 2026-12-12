import axe from "axe-core";

/**
 * 描いた部品を axe で確かめ、違反を「規則：どこ」の一覧で返す（#369）。
 * jsdom では色の見え方（コントラスト）を計れないので、その規則だけは外す（画面のテストで見る）。
 */
export async function accessibilityViolations(container: Element): Promise<string[]> {
  const result = await axe.run(container, { rules: { "color-contrast": { enabled: false } } });
  return result.violations.flatMap((violation) =>
    violation.nodes.map((node) => `${violation.id}：${node.target.join(" ")}`),
  );
}
