// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";
import { recentBooks, rememberBook } from "./recentBooks";

describe("最近開いた本（Console Home。#515）", () => {
  beforeEach(() => window.localStorage.clear());

  it("新しく開いた順に、同じ本は 1 つにして、5 冊まで覚える", () => {
    for (const id of ["a", "b", "c", "a", "d", "e", "f"]) rememberBook(id);
    expect(recentBooks()).toEqual(["f", "e", "d", "a", "c"]);
  });

  it("壊れた値は空として読む", () => {
    window.localStorage.setItem("evertome.recentBooks", "{");
    expect(recentBooks()).toEqual([]);
  });
});
