// @vitest-environment jsdom
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { accessibilityViolations } from "../../test/axe";
import { Alert, AlertDescription, AlertTitle } from "./alert";
import { Badge } from "./badge";
import { Button } from "./button";
import { Card, CardContent, CardHeader, CardTitle } from "./card";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "./dialog";
import { Input } from "./input";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "./sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs";
import { Textarea } from "./textarea";

// 基本の部品（shadcn/ui の Base UI 版。#369、ADR 0051）。役割・名前・キーボードで使えること・axe

describe("ボタン", () => {
  it("押せて、止めたら押せない", async () => {
    const onClick = vi.fn();
    const { rerender } = render(<Button onClick={onClick}>作る</Button>);
    await userEvent.click(screen.getByRole("button", { name: "作る" }));
    expect(onClick).toHaveBeenCalledTimes(1);
    rerender(
      <Button onClick={onClick} disabled>
        作る
      </Button>,
    );
    expect(screen.getByRole("button", { name: "作る" })).toBeDisabled();
  });

  it("危ない操作の見た目を選べ、axe の違反がない", async () => {
    const { container } = render(<Button variant="destructive">消す</Button>);
    expect(screen.getByRole("button", { name: "消す" }).className).toContain("text-destructive");
    expect(await accessibilityViolations(container)).toEqual([]);
  });
});

describe("入力", () => {
  it("名札で見つかり、書ける。違反がない", async () => {
    const { container } = render(
      <label>
        英語の名前
        <Input />
      </label>,
    );
    await userEvent.type(screen.getByRole("textbox", { name: "英語の名前" }), "devops");
    expect(screen.getByRole("textbox", { name: "英語の名前" })).toHaveValue("devops");
    expect(await accessibilityViolations(container)).toEqual([]);
  });

  it("複数行の入力も名札で見つかる", () => {
    render(<Textarea aria-label="何が問題か" />);
    expect(screen.getByRole("textbox", { name: "何が問題か" })).toBeInTheDocument();
  });
});

describe("ダイアログ", () => {
  it("開くと題で見つかり、Escape で閉じる。開いているあいだ違反がない", async () => {
    render(
      <Dialog>
        <DialogTrigger render={<Button />}>本を消す</DialogTrigger>
        <DialogContent>
          <DialogTitle>本を消しますか</DialogTitle>
          <DialogDescription>消した本はごみ箱に移ります。</DialogDescription>
        </DialogContent>
      </Dialog>,
    );
    await userEvent.click(screen.getByRole("button", { name: "本を消す" }));
    const dialog = await screen.findByRole("dialog", { name: "本を消しますか" });
    expect(dialog).toHaveAccessibleDescription("消した本はごみ箱に移ります。");
    expect(await accessibilityViolations(document.body)).toEqual([]);
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("閉じるボタンに名前がある", async () => {
    render(
      <Dialog defaultOpen>
        <DialogContent>
          <DialogTitle>題</DialogTitle>
        </DialogContent>
      </Dialog>,
    );
    expect(await screen.findByRole("button", { name: "閉じる" })).toBeInTheDocument();
  });
});

describe("引き出し（Sheet）", () => {
  it("横から開き、題で見つかり、Escape で閉じる。違反がない", async () => {
    render(
      <Sheet>
        <SheetTrigger render={<Button aria-label="メニューを開く" />} />
        <SheetContent side="left">
          <SheetTitle>メニュー</SheetTitle>
          <a href="#x">修正</a>
        </SheetContent>
      </Sheet>,
    );
    await userEvent.click(screen.getByRole("button", { name: "メニューを開く" }));
    expect(await screen.findByRole("dialog", { name: "メニュー" })).toHaveAttribute("data-side", "left");
    expect(await accessibilityViolations(document.body)).toEqual([]);
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });
});

describe("タブ", () => {
  it("矢印のキーで移り、選んだタブの中身だけが出る。違反がない", async () => {
    const { container } = render(
      <Tabs defaultValue="trace">
        <TabsList>
          <TabsTrigger value="trace">トレース</TabsTrigger>
          <TabsTrigger value="metrics">メトリクス</TabsTrigger>
        </TabsList>
        <TabsContent value="trace">スパンの一覧</TabsContent>
        <TabsContent value="metrics">役ごとの集計</TabsContent>
      </Tabs>,
    );
    expect(screen.getByRole("tab", { name: "トレース" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("スパンの一覧");
    screen.getByRole("tab", { name: "トレース" }).focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "メトリクス" })).toHaveFocus();
    expect(await accessibilityViolations(container)).toEqual([]);
  });
});

describe("印・カード・お知らせ・表", () => {
  it("組み合わせても違反がない", async () => {
    const { container } = render(
      <main>
        <Card>
          <CardHeader>
            <CardTitle>実行の一覧</CardTitle>
          </CardHeader>
          <CardContent>
            <Alert>
              <AlertTitle>ループは止まっています</AlertTitle>
              <AlertDescription>Start で再開します。</AlertDescription>
            </Alert>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>実行</TableHead>
                  <TableHead>状態</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow>
                  <TableCell>20261212-book</TableCell>
                  <TableCell>
                    <Badge variant="secondary">完了</Badge>
                  </TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </main>,
    );
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "状態" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("ループは止まっています");
    expect(await accessibilityViolations(container)).toEqual([]);
  });
});
