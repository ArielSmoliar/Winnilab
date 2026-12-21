// Syntax was checked on the full input. Normalize string tokens individually
// so Python's Unicode escapes match literal characters without losing duplicate
// keys, numeric spellings or whitespace inside strings.
function compact(text){
  return text.replace(/"(?:[^"\\]|\\.)*"|[ \r\n\t]+/g, token=>
    token[0]==='"' ? JSON.stringify(JSON.parse(token)) : '');
}
