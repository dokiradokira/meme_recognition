using System;
using System.Collections.Generic;
using System.Drawing;

namespace CongYou {
    internal enum PoseStyle { Surrender, Flight, Echo, Veto }

    internal sealed class PoseScript {
        public static readonly Dictionary<string, PoseScript> Scripts = new Dictionary<string, PoseScript> {
            { "hands-up", new PoseScript(PoseStyle.Surrender, "現場快訊", "姿勢突然可疑", "我投降！", "目前沒有人要求你投降", Color.FromArgb(255,198,72), 82, 180) },
            { "arms-out", new PoseScript(PoseStyle.Flight, "塔台通報", "偵測到不明機翼", "准許起飛", "航班因沒有飛機取消", Color.FromArgb(106,227,255), 440, 720) },
            { "wave", new PoseScript(PoseStyle.Echo, "訊號測試", "收到你的招呼", "嗨！嗨！嗨！", "訊號太好，收到三次", Color.FromArgb(160,255,119), 520, 920) },
            { "arms-crossed", new PoseScript(PoseStyle.Veto, "評審席", "提案尚未宣讀", "駁回", "連簡報都省了", Color.FromArgb(255,108,123), 125, 55) }
        };
        public const double Impact = .78, Punchline = 2.05, Duration = 3.65;
        public readonly string Label, Setup, Reaction, Payoff;
        public readonly PoseStyle Style;
        public readonly Color Accent;
        public readonly double Pitch, Sweep;

        PoseScript(PoseStyle style, string label, string setup, string reaction, string payoff, Color accent, double pitch, double sweep) {
            Style=style;
            Label=label; Setup=setup; Reaction=reaction; Payoff=payoff; Accent=accent; Pitch=pitch; Sweep=sweep;
        }
    }

    internal sealed class PoseCut : IDisposable {
        readonly PoseScript script;
        readonly Bitmap shot;
        readonly bool animate;
        public readonly double Start;

        public PoseCut(PoseScript script, Bitmap frame, double start, bool animate) {
            this.script=script; Start=start; this.animate=animate;
            if (frame != null) {
                int width=Math.Min(frame.Width,640);
                shot=new Bitmap(frame,width,Math.Max(1,frame.Height*width/frame.Width));
            }
        }

        void DrawShot(Graphics g, Rectangle bounds, double zoom, int shift) {
            if (shot == null || bounds.Width <= 0 || bounds.Height <= 0) return;
            double scale=Math.Max(bounds.Width/(double)shot.Width,bounds.Height/(double)shot.Height)*zoom;
            float width=(float)(shot.Width*scale), height=(float)(shot.Height*scale);
            var state=g.Save();
            g.IntersectClip(bounds);
            g.DrawImage(shot,new RectangleF(bounds.X+(bounds.Width-width)/2+shift,
                bounds.Y+(bounds.Height-height)/2,width,height));
            g.Restore(state);
        }

        public void Draw(Graphics g, Rectangle bounds, double now) {
            double t=animate ? Math.Max(0,now-Start) : PoseScript.Punchline;
            bool impact=t>=PoseScript.Impact && t<PoseScript.Punchline;
            bool end=t>=PoseScript.Punchline;
            var state=g.Save();
            g.IntersectClip(bounds);
            try {
                using (var backdrop=new SolidBrush(Color.FromArgb(15,19,29)))
                using (var panel=new SolidBrush(Color.FromArgb(224,15,19,29)))
                using (var accent=new SolidBrush(script.Accent)) {
                    g.FillRectangle(backdrop,bounds);
                    if (impact && script.Style == PoseStyle.Echo) {
                        // Each echo appears on a separate hit, leaving room for the next duplicate.
                        int count=Math.Min(3,1+(int)((t-PoseScript.Impact)/.15));
                        for (int i=0;i<count;i++) {
                            int left=bounds.X+i*bounds.Width/3, right=bounds.X+(i+1)*bounds.Width/3;
                            var cell=Rectangle.FromLTRB(left,bounds.Top,right,bounds.Bottom);
                            DrawShot(g,cell,1,0);
                            g.FillRectangle(accent,left,bounds.Top,2,bounds.Height);
                        }
                    } else {
                        double zoom=1;
                        int shift=0;
                        if (impact && script.Style == PoseStyle.Surrender) {
                            zoom=1.32;
                            double elapsed=t-PoseScript.Impact;
                            shift=(int)(Math.Sin(elapsed*65)*Math.Exp(-elapsed*7)*bounds.Width*.045);
                        }
                        DrawShot(g,bounds,zoom,shift);
                    }
                    int header=Math.Max(1,bounds.Height/6);
                    int footer=Math.Max(1,bounds.Height/4);
                    var top=new Rectangle(bounds.X,bounds.Y,bounds.Width,header);
                    var bottom=new Rectangle(bounds.X,bounds.Bottom-footer,bounds.Width,footer);
                    g.FillRectangle(panel,top);
                    g.FillRectangle(panel,bottom);
                    Cut.Caption(g,script.Label,top,Math.Max(1,header*.67f),script.Accent);
                    if (impact) {
                        var center=new Rectangle(bounds.X,bounds.Y+header,bounds.Width,bounds.Height-header-footer);
                        if (script.Style == PoseStyle.Flight) {
                            int y=center.Bottom-(int)(Math.Min(1,(t-PoseScript.Impact)/.65)*center.Height);
                            g.FillRectangle(accent,center.X,y,center.Width,2);
                        } else if (script.Style == PoseStyle.Veto) {
                            var stamp=new Rectangle(center.X+center.Width/4,center.Y+center.Height/6,center.Width/2,center.Height*2/3);
                            using (var pen=new Pen(script.Accent,Math.Max(1,bounds.Height*.022f))) g.DrawRectangle(pen,stamp);
                        }
                        Cut.Caption(g,script.Reaction,center,Math.Max(1,bounds.Height*.24f),script.Accent);
                    }
                    Cut.Caption(g,end ? script.Payoff : script.Setup,bottom,Math.Max(1,bounds.Height*.115f),
                        end ? script.Accent : Color.White);
                }
            } finally { g.Restore(state); }
        }

        public void Dispose() { if (shot != null) shot.Dispose(); }
    }
}
