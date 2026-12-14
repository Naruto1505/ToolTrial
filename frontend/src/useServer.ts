import { useEffect, useEffectEvent, useRef, useState } from "react";
import * as api from "./api";
import { datasets, type Config } from "./engine";

// A result is visible only for the input and connection that requested it.
function useQuery<T>(key: string, load: (signal:AbortSignal)=>Promise<T>,
                     fail:(error:Error)=>void, delay=0) {
  const [result,set] = useState<{key:string; data:T}>();
  const start = useEffectEvent(load);
  const failed = useEffectEvent(fail);
  useEffect(()=>{
    if (!key) { set(undefined); return; }
    const controller = new AbortController();
    const {signal} = controller;
    const timer = setTimeout(()=>{
      start(signal).then(data=>{
        if (!signal.aborted) set({key,data});
      }).catch(error=>{ if (!signal.aborted) failed(error); });
    },delay);
    return ()=>{ clearTimeout(timer); controller.abort(); };
  },[key,delay]);
  return key && result?.key === key ? result.data : undefined;
}

type Pending = {config:Config; key:string; digest:string};
const pendingKey = "tooltrial.pending.v1";
function pendingSave():Pending | undefined {
  try {
    const item = JSON.parse(sessionStorage.getItem(pendingKey) || "null");
    if (item && /^[0-9a-f]{32}$/.test(item.key) && api.validConfig(item.config) &&
        item.digest === datasets[item.config.suite as Config["suite"]].digest)
      return item;
  } catch { /* Keep the in-memory key when storage is disabled. */ }
}

export function useServer(config:Config, page:string, request:string,
                          onSaved:(entry:api.ServerEntry)=>void) {
  const [active,select] = useState(false);
  const [epoch,bump] = useState(0);
  const [error,setError] = useState<Error>();
  const [restoreId,restore] = useState<string>();
  const [saving,busy] = useState(false);
  const [pending,remember] = useState(pendingSave);
  const write = useRef<AbortController | null>(null);
  const [revision,refresh] = useState(0);

  function switchMode(connected:boolean) {
    if (write.current) return;
    setError(undefined);
    if (!connected) restore(undefined);
    select(connected);
    bump(n=>n+1);
  }
  const session = active && !error ? String(epoch) : "";
  const backend = useQuery(session, api.health, setError);
  const ready = backend ? session : "";
  const comparison = useQuery(ready && page !== "Playground" && page !== "Datasets"
    ? JSON.stringify([ready,api.wire(config),restoreId]) : "",
    signal=>api.evaluate(config,signal,restoreId), setError, 100);
  const prediction = useQuery(ready && page==="Playground" && request.trim()
    ? JSON.stringify([ready,request,config.threshold]) : "",
    signal=>api.predict(request,config.threshold,signal), setError, 300);
  const entries = useQuery(ready && page==="Experiments" ? ready+"-"+revision : "",
    api.history,setError);

  useEffect(()=>{
    if (!ready) return;
    const controller = new AbortController();
    const timer = setInterval(()=>{
      api.health(controller.signal).then(current=>{
        if (current !== backend && !controller.signal.aborted)
          setError(new api.Incompatible("Storage changed. Reconnect to refresh history."));
      }).catch(e=>{ if (!controller.signal.aborted) setError(e); });
    },30000);
    return ()=>{ clearInterval(timer); controller.abort(); };
  },[ready,backend]);

  function clearPending() {
    try { sessionStorage.removeItem(pendingKey); } catch { /* optional */ }
    remember(undefined);
  }

  async function save(c:Config) {
    if (write.current || !ready) return;
    const item = pending ?? {config:c,digest:datasets[c.suite].digest,key:crypto.randomUUID().replaceAll("-","")};
    const controller = new AbortController();
    write.current = controller;
    busy(true);
    remember(item);
    try { sessionStorage.setItem(pendingKey,JSON.stringify(item)); } catch { /* optional */ }
    try {
      const result = await api.savePair(item.config,item.key,controller.signal);
      clearPending();
      refresh(n=>n+1);
      onSaved(result.saved!);

    } catch (e) {
      setError(e as Error);
    } finally {
      write.current = null;
      busy(false);
    }
  }
  const status = !active ? "Browser only" : error instanceof api.Incompatible ?
    "Incompatible dataset or API" : error ? "Backend unavailable" :
    backend ? "Connected" : "Checking connection";
  return {active,backend,switchMode,error,status,comparison,prediction,entries,restore,
          save,saving,pending,clearPending,refresh:()=>refresh(n=>n+1)};
}
