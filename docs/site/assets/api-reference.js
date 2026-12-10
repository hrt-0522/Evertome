// API リファレンスのページ：api/openapi.json（data/generated.js の reference）を、資源ごとにまとめて描く。

(function () {
  "use strict";

  const reference = window.TC_DOCS.generated.reference;
  const document_ = reference.openapi;
  const untyped = reference.untyped;
  const schemas = (document_.components && document_.components.schemas) || {};
  const METHODS = ["get", "post", "put", "patch", "delete"];

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function span(className, text) {
    return element("span", className, text);
  }

  // /api/v1/books/{book_id}/revisions/... → revisions、/api/v1/books → books
  function groupOf(path) {
    const parts = path.replace(/^\/api\/v1\//, "").split("/");
    if (parts[0] === "books" && parts[2]) return parts[2];
    return parts[0];
  }

  function refName(ref) {
    return ref.replace("#/components/schemas/", "");
  }

  function isUntypedSchema(schema) {
    if (!schema || Object.keys(schema).length === 0) return true;
    return schema.type === "object" && !schema.properties && !schema.$ref && schema.additionalProperties === true;
  }

  // 型を、字下げした読みやすい形にする（$ref は下の「型」へのリンク）
  function renderSchema(schema, container, depth) {
    const indent = "  ".repeat(depth);
    if (isUntypedSchema(schema)) {
      container.appendChild(span("untyped", "型なし（何でも通る）"));
      return;
    }
    if (schema.$ref) {
      const link = element("a", "type", refName(schema.$ref));
      link.href = `#schema-${refName(schema.$ref)}`;
      container.appendChild(link);
      return;
    }
    const variants = schema.anyOf || schema.oneOf;
    if (variants) {
      variants.forEach((variant, index) => {
        if (index > 0) container.appendChild(document.createTextNode(" | "));
        renderSchema(variant, container, depth);
      });
      return;
    }
    if (schema.enum) {
      container.appendChild(span("type", schema.enum.map((value) => JSON.stringify(value)).join(" | ")));
      return;
    }
    if (schema.type === "array") {
      container.appendChild(span("type", "配列<"));
      renderSchema(schema.items || {}, container, depth);
      container.appendChild(span("type", ">"));
      return;
    }
    if (schema.type === "object" && schema.properties) {
      const required = new Set(schema.required || []);
      container.appendChild(document.createTextNode("{\n"));
      Object.entries(schema.properties).forEach(([name, property]) => {
        container.appendChild(document.createTextNode(`${indent}  ${name}`));
        container.appendChild(span(required.has(name) ? "required" : "", required.has(name) ? "*" : "?"));
        container.appendChild(document.createTextNode(": "));
        renderSchema(property, container, depth + 1);
        if (property.description) container.appendChild(document.createTextNode(`  // ${property.description}`));
        container.appendChild(document.createTextNode("\n"));
      });
      container.appendChild(document.createTextNode(`${indent}}`));
      return;
    }
    const format = schema.format ? `（${schema.format}）` : "";
    container.appendChild(span("type", `${schema.type || "?"}${format}`));
  }

  function schemaBlock(schema) {
    const block = element("div", "api-schema");
    renderSchema(schema, block, 0);
    return block;
  }

  function table(headers, rows) {
    const wrap = element("div", "table-wrap");
    const tableNode = element("table");
    const head = element("tr");
    headers.forEach((header) => head.appendChild(element("th", "", header)));
    const thead = element("thead");
    thead.appendChild(head);
    tableNode.appendChild(thead);
    const body = element("tbody");
    rows.forEach((cells) => {
      const row = element("tr");
      cells.forEach((cell) => {
        const td = element("td");
        if (cell instanceof Node) td.appendChild(cell);
        else td.textContent = cell;
        row.appendChild(td);
      });
      body.appendChild(row);
    });
    tableNode.appendChild(body);
    wrap.appendChild(tableNode);
    return wrap;
  }

  function contentSchemas(content) {
    return Object.entries(content || {}).map(([mediaType, media]) => ({ mediaType, schema: media.schema || {} }));
  }

  function renderOperation(path, method, operation) {
    const key = `${method.toUpperCase()} ${path}`;
    const details = element("details", "api-operation");
    details.id = operation.operationId;
    details.dataset.search = `${key} ${operation.operationId} ${operation.summary || ""} ${operation.description || ""}`.toLowerCase();

    const summary = element("summary");
    summary.appendChild(span(`method ${method.toUpperCase()}`, method.toUpperCase()));
    summary.appendChild(span("api-path", path));
    if (untyped[key]) summary.appendChild(span("badge protected", "型がまだ"));
    summary.appendChild(span("api-summary", operation.summary || ""));
    details.appendChild(summary);

    const body = element("div", "api-operation-body");
    const idLine = element("p");
    idLine.appendChild(document.createTextNode("operation_id: "));
    idLine.appendChild(element("code", "", operation.operationId));
    body.appendChild(idLine);
    if (operation.description) body.appendChild(element("p", "", operation.description));

    const parameters = operation.parameters || [];
    if (parameters.length) {
      body.appendChild(element("h4", "", "パラメータ"));
      body.appendChild(
        table(
          ["名前", "場所", "要るか", "型"],
          parameters.map((parameter) => [
            parameter.name,
            parameter.in,
            parameter.required ? "要る" : "",
            schemaBlock(parameter.schema || {}),
          ]),
        ),
      );
    }

    if (operation.requestBody) {
      body.appendChild(element("h4", "", "送る中身"));
      contentSchemas(operation.requestBody.content).forEach(({ mediaType, schema }) => {
        body.appendChild(element("p", "id-cell", mediaType));
        body.appendChild(schemaBlock(schema));
      });
    }

    body.appendChild(element("h4", "", "答え"));
    body.appendChild(
      table(
        ["状態", "説明", "中身"],
        Object.entries(operation.responses || {}).map(([status, response]) => {
          const cell = element("div");
          contentSchemas(response.content).forEach(({ mediaType, schema }) => {
            cell.appendChild(element("div", "id-cell", mediaType));
            cell.appendChild(schemaBlock(schema));
          });
          return [status, response.description || "", cell];
        }),
      ),
    );

    if (untyped[key]) {
      body.appendChild(element("p", "", `型がまだの点：${untyped[key].join("・")}（api/spectral.json の overrides。#144〜#148 で埋める）`));
    }
    details.appendChild(body);
    return details;
  }

  // ---- 操作を資源ごとに並べる ----

  const groups = new Map();
  let operationCount = 0;
  Object.entries(document_.paths)
    .sort(([left], [right]) => left.localeCompare(right))
    .forEach(([path, item]) => {
      METHODS.forEach((method) => {
        if (!item[method]) return;
        const group = groupOf(path);
        if (!groups.has(group)) groups.set(group, []);
        groups.get(group).push([path, method, item[method]]);
        operationCount += 1;
      });
    });

  const groupsContainer = document.getElementById("api-groups");
  const toc = document.getElementById("api-toc");
  Array.from(groups.keys())
    .sort()
    .forEach((group) => {
      const section = element("section", "api-group");
      section.id = `group-${group}`;
      section.appendChild(element("h2", "", group));
      groups.get(group).forEach(([path, method, operation]) => section.appendChild(renderOperation(path, method, operation)));
      groupsContainer.appendChild(section);
      const item = element("li");
      const link = element("a", "", group);
      link.href = `#group-${group}`;
      item.appendChild(link);
      toc.appendChild(item);
    });
  const schemaItem = element("li");
  const schemaLink = element("a", "", "型");
  schemaLink.href = "#schemas";
  schemaItem.appendChild(schemaLink);
  toc.appendChild(schemaItem);

  // ---- 型 ----

  const schemaContainer = document.getElementById("api-schemas");
  Object.keys(schemas)
    .sort()
    .forEach((name) => {
      const card = element("div", "api-schema-card");
      card.id = `schema-${name}`;
      card.appendChild(element("h3", "", name));
      if (schemas[name].description) card.appendChild(element("p", "", schemas[name].description));
      card.appendChild(schemaBlock(schemas[name]));
      schemaContainer.appendChild(card);
    });

  // ---- まとめと絞り込み ----

  const untypedCount = Object.keys(untyped).length;
  const summaryBox = document.getElementById("api-summary");
  summaryBox.appendChild(element("strong", "", `${operationCount} の操作・${Object.keys(schemas).length} の型（API のバージョン ${document_.info.version}）。`));
  summaryBox.appendChild(
    document.createTextNode(
      untypedCount
        ? ` そのうち ${untypedCount} の操作は、送る中身か答えにまだ型がありません（「型がまだ」の札）。型付けの Issue（#144〜#148）で埋めていきます。`
        : " すべての操作に型が付いています。",
    ),
  );

  const filter = document.getElementById("api-filter");
  filter.addEventListener("input", () => {
    const words = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
    document.querySelectorAll(".api-operation").forEach((operation) => {
      operation.hidden = !words.every((word) => operation.dataset.search.includes(word));
    });
    document.querySelectorAll(".api-group[id^='group-']").forEach((section) => {
      section.hidden = !section.querySelector(".api-operation:not([hidden])");
    });
  });

  // URL の #operation_id で開いたら、その操作を開く
  if (location.hash) {
    const target = document.getElementById(location.hash.slice(1));
    if (target && target.tagName === "DETAILS") {
      target.open = true;
      target.scrollIntoView();
    }
  }
})();
