// Compare only against locally generated fixtures. Parse only to check syntax.
// The imported object never enters the DOM or the renderer. Reject duplicate keys, new fields and altered values.
function compact(text){
  let quoted=false, slash=false, result='';
  for(const c of text){
    if(!quoted && ' \r\n\t'.includes(c))continue;
    result+=c;
    if(slash)slash=false;
    else if(c==='\\')slash=true;
    else if(c==='"')quoted=!quoted;
  }
  return result;
}
