// Traduction : les textes viennent de /i18n (fichiers lang/*.json), la langue est celle des reglages
let LANG='',TEXT={},META={ordinals:{other:'{n}'}};
const fill=(text,vars)=>text.replace(/\{(\w+)\}/g,(m,k)=>vars&&k in vars?vars[k]:m);
function t(key,vars){return fill(TEXT[key]??key,vars)}
// pluriel : cle.one ou cle.other (en francais, 0 est au singulier)
function tn(key,n,vars){return t(key+(n===1||n===0&&META.zero_is_one?'.one':'.other'),{n,...vars})}
const ordinal=n=>fill(META.ordinals[n]??META.ordinals.other,{n});
// textes fixes de la page : <element data-i18n="cle">
function applyStatic(){
  document.querySelectorAll('[data-i18n]').forEach(e=>e.textContent=t(e.dataset.i18n));
  document.title=t('app.title');document.documentElement.lang=LANG}
async function loadLanguage(code){
  if(code===LANG)return false;
  const pack=await (await fetch('/i18n?lang='+encodeURIComponent(code))).json();
  TEXT=pack.text;META=pack.meta;LANG=code;applyStatic();return true}
