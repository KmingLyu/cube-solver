// 前端的記號轉換與 Python notation/mapping.py 使用相同規則。
// 動畫仍使用標準記號；切換顯示不需要重新搜尋解法。

export function expandNotation(text, aliases = {}) {
  const tokens = text.replaceAll("(", " ").replaceAll(")", " ").trim().split(/\s+/).filter(Boolean);
  return tokens.flatMap((token) => {
    if (Object.hasOwn(aliases, token)) return aliases[token];
    if (!/^[URFDLBxyz](2'?|')?$/.test(token)) {
      throw new Error(`無法轉換代號「${token}」，請先確認目前的記號設定與輸入。`);
    }
    return [token.replace(/2'$/, "2")];
  });
}

export function collapseNotation(tokens, aliases = {}) {
  // 先比序列長度，相同長度再比代號，與後端最長匹配規則一致。
  const candidates = Object.entries(aliases).sort(
    (a, b) => b[1].length - a[1].length || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0),
  );
  const result = [];
  for (let i = 0; i < tokens.length;) {
    const match = candidates.find(([, seq]) =>
      seq.every((token, offset) => tokens[i + offset] === token),
    );
    if (match) {
      result.push(match[0]);
      i += match[1].length;
    } else {
      result.push(tokens[i]);
      i++;
    }
  }
  return result.join(" ");
}

export function translateNotation(text, from = {}, to = {}) {
  const tokens = expandNotation(text, from);
  const result = collapseNotation(tokens, to);
  // 自訂代號可能重新定義 R 等標準名稱；不可讓切換記號改變原本的方塊狀態。
  if (expandNotation(result, to).join(" ") !== tokens.join(" ")) {
    throw new Error("自訂代號與標準記號衝突，無法完整表示這段打亂，請調整代號名稱。");
  }
  return result;
}
