// @vitest-environment jsdom
import {afterEach,beforeEach,expect,it,vi} from "vitest";
import {act,cleanup,fireEvent,render,screen,waitFor,within} from "@testing-library/react";
import App from "./App";
import {compare,datasets,qwenDemo,methods,run,tools} from "./engine";
import {decode,method,probability,wire} from "./api";

const button = (name:string) => {
  const dialog = document.querySelector<HTMLElement>("dialog[open]");
  return (dialog ? within(dialog) : screen).getByRole("button", {name});
};
const click = (name:string) => fireEvent.click(button(name));
const connect = () => {
  // The connected comparison fixture exercises the original Qwen pair.
  const baseline = screen.queryByLabelText("Baseline");
  if (baseline) {
    fireEvent.change(baseline, {target:{value:qwenDemo.before}});
    fireEvent.change(screen.getByLabelText("Candidate"), {target:{value:qwenDemo.after}});
  }
  const sidebar = screen.getByRole("complementary");
  fireEvent.click(within(sidebar).getByRole("button", {name:"Session mode"}));
  click("Connected mode");
};
const capabilities = {version:1,backend:"sqlite",routers:["search","ml","qwen","qwen-few","gpt-oss-120b"],
  suites:{standard:datasets.standard.digest,challenge:datasets.challenge.digest}};
const c = wire(qwenDemo);
const d = compare(qwenDemo);
function summary(r:typeof d.a) {
  return {correct:r.correct,wrong_writes:r.wrong,total:r.total,abstained:r.abstain,unknown:0};
}
function report(r:typeof d.a) {
  return {digest:c.digest,summary:summary(r),rows:r.rows.map(row=>({...row,
    calls:row.empty?[]:[row.call], wrong_write:row.write}))};
}
const ids = (k:"fixed"|"reg"|"newWrite")=>d.rows.filter(r=>r[k]).map(r=>r.id);
const result = {config:c,a:report(d.a),b:report(d.b),
  changes:{fixed:ids("fixed"),regressions:ids("reg"),new_wrong_writes:ids("newWrite"),correct_delta:19},
  chart:Object.fromEntries(methods.map(m=>[method(m),summary(run("standard",m,45))]))};
const pair = {id:"a".repeat(32),baseline:"b".repeat(32),candidate:"c".repeat(32),
  config:c,created_at:new Date().toISOString(),trace_id:"d".repeat(32)};
const reply = (value:unknown)=>Response.json(value);
const scores = Object.fromEntries([...tools,"none"].map(t=>[t,.01]));
const prediction = (tool:string)=>reply({ml:{calls:[tool],scores:{...scores,[tool]:.9}},
  search:{calls:[],scores}});
const fetcher=vi.fn();
beforeEach(()=>{
  localStorage.clear();
  sessionStorage.clear();
  vi.stubGlobal("fetch",fetcher);
  window.scrollTo=vi.fn();
  window.matchMedia=vi.fn().mockReturnValue({matches:false});
  HTMLDialogElement.prototype.showModal=function(){this.open=true;};
  HTMLDialogElement.prototype.close=function(){this.open=false;};
  fetcher.mockReset().mockImplementation(async (url:string)=>{
    if(url.endsWith("capabilities"))return reply(capabilities);
    if(url.endsWith("preview"))return reply(result);
    return reply([]);
  });
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});

it("keeps offline history and makes no requests until explicitly connected",async()=>{
  render(<App/>);
  click("Experiments"); click("Save comparison");
  const local=localStorage.getItem("tooltrial.b.history");
  expect(local).toBeTruthy();
  expect(fetcher).not.toHaveBeenCalled();
  connect();
  await screen.findByText("Server history · Refresh");
  expect(screen.queryByLabelText("Remove comparison")).toBeNull();
  click("Use browser mode");
  expect(button("Remove comparison")).toBeTruthy();
  expect(localStorage.getItem("tooltrial.b.history")).toBe(local);
});

it("requires a real compatible health check and offers retry",async()=>{
  fetcher.mockRejectedValueOnce(new Error()).mockResolvedValueOnce(reply({...capabilities,suites:{}}));
  render(<App/>);connect();
  await screen.findByText("Backend unavailable");
  click("Retry connection");
  await screen.findByText("Incompatible dataset or API");
  expect(screen.queryByText("54.2%")).toBeNull();
  click("Retry connection");
  await screen.findByText("FastAPI · SQLite");
  await screen.findByText(/identical predictions/);
});

it("maps methods and rejects invalid percentages, rows and dataset identities",()=>{
  expect(methods.map(method)).toEqual(["search","base","ml","qwen","qwen-few","gpt-oss-120b"]);
  expect(c.threshold).toBe(.45);
  expect(probability(22)).toBe(.22);
  for(const n of [.45,21,101,NaN])expect(()=>probability(n)).toThrow();
  expect(()=>decode({...result,a:{...result.a,digest:"changed"}},qwenDemo)).toThrow();
  expect(()=>decode({...result,b:{...result.b,rows:[]}},qwenDemo)).toThrow();
  const reversed = {...result,a:{...result.a,rows:[...result.a.rows].reverse()}};
  expect(decode(reversed,qwenDemo).d.rows).toEqual(d.rows);
});

it("debounces prompts and ignores an obsolete Python response",async()=>{
  render(<App/>);click("Playground");
  const field=screen.getByLabelText("Support request");
  fireEvent.change(field,{target:{value:" "}});
  connect();await screen.findByText("FastAPI · SQLite");
  let resolve!:(value:Response)=>void;
  fetcher.mockImplementationOnce(()=>new Promise<Response>(done=>{resolve=done;}));
  fireEvent.change(field,{target:{value:"first"}});
  await waitFor(()=>expect(fetcher).toHaveBeenCalledTimes(2));
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({prompt:"first",threshold:.45});
  fetcher.mockResolvedValueOnce(prediction("track_order"));
  fireEvent.change(field,{target:{value:"second"}});
  await screen.findByText("Classifier decision · Python");
  expect(fetcher.mock.calls[1][1].signal.aborted).toBe(true);
  await act(async()=>{resolve(prediction("issue_refund"));});
  await waitFor(()=>expect(screen.getAllByText("track_order").length).toBe(2));
  expect(document.querySelector(".inset code")?.textContent).toBe("track_order");
});

it("protects double saves, retries with the same ID and restores stored results",async()=>{
  const keys:string[]=[];
  fetcher.mockImplementation(async(url:string,options:RequestInit)=>{
    if(url.endsWith("capabilities"))return reply(capabilities);
    if(url.endsWith("preview"))return reply(result);
    if(options.method==="POST"){
      keys.push(JSON.parse(String(options.body)).id);
      if(keys.length===1)throw Error();
    }
    const saved={...pair,id:keys[0]};
    if(url.endsWith("/comparisons") && !options.method)return reply(keys.length?[saved]:[]);
    return reply({...result,...saved});
  });
  render(<App/>);click("Experiments");connect();
  await screen.findByText("Server history · Refresh");
  const save=await screen.findByText("Save comparison");
  fireEvent.click(save);fireEvent.click(save);
  await screen.findByText("Retry connection");
  expect(keys).toHaveLength(1);
  click("Retry connection");
  fireEvent.click(await screen.findByText("Retry save"));
  await screen.findByText("Comparison saved on server");
  expect(keys).toEqual([keys[0],keys[0]]);
  fireEvent.click(await screen.findByText(/standard ·/));
  await waitFor(()=>expect(fetcher.mock.calls.some(([path])=>path.endsWith("/"+keys[0]))).toBe(true));
  expect(localStorage.getItem("tooltrial.b.history")).toBeNull();
});

it("exports connected comparison provenance",async()=>{
  const capture=vi.fn(()=> "blob:local");
  vi.stubGlobal("URL",{createObjectURL:capture,revokeObjectURL:vi.fn()});
  vi.spyOn(HTMLAnchorElement.prototype,"click").mockImplementation(()=>{});
  render(<App/>);connect();
  await screen.findByText(/identical predictions/);
  click("Export JSON");
  const blob=(capture.mock.calls as unknown as [Blob][])[0][0];
  const text=await new Promise<string>(resolve=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result));
    reader.readAsText(blob);
  });
  expect(JSON.parse(text)).toMatchObject({source:"FastAPI",recordedQwen:true,digest:c.digest});
  vi.restoreAllMocks();
});

it("exports hosted evidence and metrics without a provider request", async () => {
  let file: Blob | undefined;
  vi.stubGlobal("URL", {createObjectURL:(b:Blob)=>{file=b;return "blob:local";},revokeObjectURL:vi.fn()});
  vi.spyOn(HTMLAnchorElement.prototype,"click").mockImplementation(()=>{});
  render(<App/>);
  click("Export JSON");
  const reader = new FileReader();
  const text = await new Promise<string>(resolve => {
    reader.onload=()=>resolve(String(reader.result));
    reader.readAsText(file!);
  });
  expect(JSON.parse(text)).toMatchObject({
    source:"Browser", recordedQwen:false, recordedGPT:{
      model:"openai/gpt-oss-120b", suite:"standard", total:36657, count:72,
    }, comparison:{b:{correct:72, wrong:0}},
  });
  expect(fetcher).not.toHaveBeenCalled();
  vi.restoreAllMocks();
});
