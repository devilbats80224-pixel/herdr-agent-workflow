import { View, div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { focused, props, run, spaces, theme } from "herdr";
import { launchOptions, phases } from "./workflow.mjs";

const caption=(text,t)=>div().text_size(13).text_color(t.muted).child(text);

export default class WorkflowDesk extends View {
  init() { this.pending=false; this.status=""; }
  select(id,cx) {
    if (this.pending) return;
    const visible=spaces();
    const space=focused()?.space ?? visible.find(p=>p.active)?.id;
    const folder=props()?.folder;
    const current=visible.find(p=>p.id===space);
    if (!current || current.machine || current.folder!==folder) {
      this.status="只能從已綁定的本機練習工作區啟動。";
      cx.notify(); return;
    }
    this.pending=true; this.status="正在開啟面板…"; cx.notify();
    cx.spawn(async (taskCx)=>{
      try {
        run("tab.new",launchOptions(id,{space,folder}));
        this.status="已請 Herdr 開啟面板。確認有新分頁，再看登入與輸出。";
      } catch (_) { this.status="未能開啟面板；請確認 Herdr Core 與代理程式是否就緒。"; }
      finally { this.pending=false; taskCx.notify(); }
    });
  }
  render() {
    const t=theme();
    return v_flex().size_full().bg(t.canvas).p(18).gap(10).children([
      div().text_size(11).text_color(t.accent).child("PLAYBOOK / 01"),
      div().text_size(25).text_color(t.foreground).child("雙代理練習台"),
      caption("按下步驟開新面板。先確認需求和規格，再實作、交叉審查。",t),
      ...phases.map((phase)=> h_flex().gap(10).p(9).bg(t.surface).children([
        div().text_size(14).text_color(t.accent).child(phase.step),
        v_flex().flex_1().gap(3).children([
          div().text_size(15).text_color(t.foreground).child(phase.title+"  ·  "+phase.role),
          caption(phase.detail,t)
        ]),
        div().id("launch-"+phase.id).p(6).bg(t.solid).text_color(t.solid_foreground)
          .on_click((_event,cx)=>this.select(phase.id,cx)).child("開啟")
      ])),
      caption(this.status || "在各面板用白話交代；此介面不會自動傳送對話、推送或部署。",t)
    ]);
  }
}
