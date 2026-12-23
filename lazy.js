function ZDeferredChildView({visible,children}){
 const [visited,setVisited]=Q.useState(false);
 Q.useLayoutEffect(()=>{if(visible&&!visited)setVisited(true)},[visible,visited]);
 return visible||visited?children:null;
}
