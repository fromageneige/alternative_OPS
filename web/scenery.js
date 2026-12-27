// tirs laser dans tous les sens : [depart, hauteur %, inclinaison en degres, couleur, duree en s]
[[.05,8,12,0,6.7],[.55,17,188,1,10],[.3,24,-9,2,5],[.8,31,171,0,6.7],[.15,39,34,1,10],[.65,46,196,2,6.7],[.4,52,-14,0,10],
 [.9,58,166,1,5],[.25,66,7,2,10],[.7,72,-32,0,6.7],[.5,79,213,1,6.7],[.1,86,-6,2,5],[.85,93,145,0,10],[.35,50,62,1,6.7],[.6,44,-112,2,10]]
.forEach(([o,y,a,c,d])=>{const u=el('u'),l=el('i');u.style.top=y+'%';u.style.transform='rotate('+a+'deg)';
  l.style.animationDuration=d+'s';l.style.animationDelay=-(o*d)+'s';l.style.color=['#ff6a13','#19d3ff','#ff3b4e'][c];u.append(l);$('#fx').append(u)});
// fumee : un nuage de bruit dessine une seule fois, qui se raccorde a lui-meme de gauche a droite
function cloud(seed){
  const W=384,H=192,c=document.createElement('canvas'),g=c.getContext('2d');c.width=W;c.height=H;
  const img=g.createImageData(W,H),rnd=(x,y)=>{const n=Math.sin(x*127.1+y*311.7+seed*74.7)*43758.5453;return n-Math.floor(n)};
  const noise=(x,y,per)=>{const i=Math.floor(x),j=Math.floor(y),u=x-i,v=y-j,a=u*u*(3-2*u),b=v*v*(3-2*v),k=(i+1)%per;
    return (rnd(i%per,j)*(1-a)+rnd(k,j)*a)*(1-b)+(rnd(i%per,j+1)*(1-a)+rnd(k,j+1)*a)*b};
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){
    let v=0,amp=.5;for(let o=0;o<5;o++){const per=4<<o;v+=amp*noise(x/W*per,y/H*per/2,per);amp/=2}
    const q=(y*W+x)*4;img.data[q]=170;img.data[q+1]=200;img.data[q+2]=240;img.data[q+3]=255*Math.max(0,Math.min(1,(v-.36)*2.8))}
  g.putImageData(img,0,0);return 'url('+c.toDataURL()+')'}
// radar : un point s'allume quand le balayage passe dessus (angle, distance au centre)
const scenes=el('div','scenes'),COLORS=['#19d3ff','#ff6a13','#ff3b4e','#8a3bff'];
function scene(name){const d=el('div','scene '+name);scenes.append(d);return d}
{const radar=el('div','radar');radar.append(el('div','sweep'));
 [[25,.55],[80,.8],[130,.3],[170,.68],[235,.85],[290,.45],[330,.72]].forEach(([a,r])=>{const d=el('b'),rad=a*Math.PI/180;
   d.style.left=(50+50*r*Math.sin(rad))+'%';d.style.top=(50-50*r*Math.cos(rad))+'%';d.style.animationDelay=(a/360*4-4)+'s';radar.append(d)});
 scene('dial').append(radar)}
// pseudo-hasard stable : le decor est le meme a chaque chargement
const spread=n=>{const v=Math.sin(n*91.7)*43758.5453;return v-Math.floor(v)};
{const d=scene('beams');[8,36,64,92].forEach((x,i)=>{const s=el('s');s.style.left=x+'%';s.style.color=COLORS[i%2?1:0];
  s.style.animationDelay=-i*4.3+'s';s.style.animationDuration=9+i*1.7+'s';d.append(s)})}
{const d=scene('sparks');for(let i=0;i<46;i++){const s=el('s'),size=4+spread(i)*10,t=9+spread(i+50)*12;
  s.style.left=spread(i+100)*100+'%';s.style.width=s.style.height=size+'px';s.style.color=COLORS[i%3];
  s.style.setProperty('--dx',(spread(i+150)-.5)*24+'vw');s.style.animationDuration=t+'s';s.style.animationDelay=-spread(i+200)*t+'s';d.append(s)}}
{const d=scene('floor'),s=el('s');s.append(el('em'));d.append(s)}
{const d=scene('aims');for(let i=0;i<7;i++){const s=el('s');
  s.style.left=8+spread(i+3)*84+'%';s.style.top=18+spread(i+13)*68+'%';s.style.color=COLORS[i%3];
  s.style.setProperty('--w',8+spread(i+23)*12+'vmin');s.style.setProperty('--t',9+spread(i+33)*9+'s');
  s.style.setProperty('--dx',(spread(i+43)-.5)*40+'vw');s.style.setProperty('--dy',(spread(i+53)-.5)*34+'vh');d.append(s)}}
// ordre d'empilement : image, couleurs, fumee, scene du moment (les tirs laser restent devant)
$('#bg').after(el('div','tint a'),el('div','tint b'),el('div','tint c'),
  ...['smoke far','smoke'].map((cls,n)=>{const d=el('div',cls);d.style.backgroundImage=cloud(n+1);return d}),scenes);
let sceneAt=0;scenes.children[0].classList.add('on');
setInterval(()=>{scenes.children[sceneAt].classList.remove('on');sceneAt=(sceneAt+1)%scenes.children.length;scenes.children[sceneAt].classList.add('on')},40000);
