const recentZViews=new Map();
function clearZView(layer,topic){
 for(const [item,timer] of recentZViews)if(item.layer===layer&&(topic===undefined||topic===item.topic)){
   clearTimeout(timer);recentZViews.delete(item);
   if(topic!==undefined)return item.snapshot;
 }
}
function retainZView(layer,topic,store){
 if(!layer.remoteView||layer.disposed)return;
 const state=store.getState(),snapshot=state.snapshot;
 if(state.status!=='live'||!state.projectionReady||!snapshot||snapshot.sessionId!==yc(topic)||
    !snapshot.logEpoch||!Number.isSafeInteger(snapshot.seq)||snapshot.seq<0||
    state.optimisticCommands?.length||store.recovery||!store.subscriptionHasAppliedBase)return;
 const count=snapshot.rows?.window?.length;
 if(!Number.isInteger(count)||count>18000)return;
 clearZView(layer,topic);
 const item={layer,topic,snapshot,count};
 recentZViews.set(item,setTimeout(()=>recentZViews.delete(item),600000));
 let rows=0;for(const x of recentZViews.keys())rows+=x.count;
 while(recentZViews.size>48||rows>40000){
  const x=recentZViews.keys().next().value;rows-=x.count;
  clearTimeout(recentZViews.get(x));recentZViews.delete(x);
 }
}
