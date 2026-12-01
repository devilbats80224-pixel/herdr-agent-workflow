import { View, div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { focused, panes, props, run, spaces, theme } from "herdr";
import { selectPhase, phases } from "./workflow.mjs";

const caption=(text,t)=>div().text_size(13).text_color(t.muted).child(text);

export default class WorkflowDesk extends View {
  init() { this.status=""; }
  select(id,cx) {
    try {
      const visible=spaces();
      const current=focused();
      const active=visible.find(p=>p.active);
      const role=selectPhase(id,props(),current?.space ?? active?.id,
        current?.tab ?? active?.tabs?.find(t=>t.active)?.id,visible,panes(),
        text=>cx.write_to_clipboard(text),run);
      this.status="已複製。請先確認切到 "+role+" 的對話，再貼上並自行送出。";
    } catch (error) { this.status=error instanceof Error?error.message:"無法切換到指定面板。"; }
    cx.notify();
  }
  render() {
    const t=theme();
    return v_flex().size_full().bg(t.canvas).p(18).gap(10).children([
      div().text_size(11).text_color(t.accent).child("PLAYBOOK / 01"),
      div().text_size(25).text_color(t.foreground).child("雙代理練習台"),
      caption("只用這一頁的 Claude 與 Codex。按步驟會複製提示並切換焦點。",t),
      ...phases.map((phase)=> h_flex().gap(10).p(9).bg(t.surface).children([
        div().text_size(14).text_color(t.accent).child(phase.step),
        v_flex().flex_1().gap(3).children([
          div().text_size(15).text_color(t.foreground).child(phase.title+"  ·  "+phase.role),
          caption(phase.detail,t)
        ]),
        div().id("launch-"+phase.id).p(6).bg(t.solid).text_color(t.solid_foreground)
          .on_click((_event,cx)=>this.select(phase.id,cx)).child("複製並切換")
      ])),
      caption(this.status || "先確認看到代理輸入框，再貼上並自行送出。此介面不開分頁、不自動送出。",t)
    ]);
  }
}
