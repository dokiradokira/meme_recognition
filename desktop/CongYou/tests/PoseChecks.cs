using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;

namespace CongYou {
    internal static class PoseChecks {
        static void Assert(bool condition, string label) {
            if (!condition) throw new Exception(label);
            Console.WriteLine("PASS " + label);
        }

        public static void Run() {
            var directory = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "pose-assets");
            PoseCuts(directory);
            using (var display = new PoseDisplay(directory))
            using (var still = new Bitmap(640,480))
            using (var render = new Bitmap(800,600))
            using (var graphics = Graphics.FromImage(render)) {
                Assert(display.Show(display.Ticket(false),"hand-on-chin",still,true,0,false) &&
                    display.HasStill && !display.HasCut && display.Caption == "让我想想","chin caption and optional still");
                display.DrawMeme(graphics,new Rectangle(430,20,320,180),0);
                display.Advance(1);
                Assert(!display.HasStill && display.HasMeme,"one-second still returns to the chin meme");
                display.Advance(10);
                Assert(display.HasMeme,"chin meme retains its existing lifetime");
                int beforeOriginal = display.Ticket(false);
                display.BeginOriginal();
                Assert(!display.HasMeme && !display.HasStill,"an original cut clears the meme and still");
                Assert(!display.Show(beforeOriginal,"hands-up",still,true,6,true) &&
                    !display.Show(display.Ticket(true),"arms-out",still,true,6,true),
                    "delayed results cannot surface during or after the original cut");
                Assert(display.Show(display.Ticket(false),"wave",null,true,7,true) && display.HasCut,
                    "new cut accepted after the original, with capture-failure fallback");
                display.DrawMeme(graphics,new Rectangle(430,20,320,180),8);
                Assert(display.Show(display.Ticket(false),"hand-on-chin",still,false,8,false) &&
                    !display.HasStill && !display.HasCut && display.Caption == "让我想想", "chin replaces the cut with freeze disabled");
                var point = new PosePoint { x=.25f,y=.75f,visibility=1 };
                var bounds = new Rectangle(40,60,640,480);
                var pixel = PoseDisplay.Project(point,bounds);
                display.Points = new[] { point };
                display.DrawSkeleton(graphics,bounds);
                Assert(pixel == new PointF(200,420) && render.GetPixel(200,420).G == 255,
                    "mirrored landmark draws once in the letterboxed video area");
                display.Dispose();
                Assert(!display.HasMeme && !display.HasStill && display.Points == null,"pose session releases still, meme and landmarks");
            }
            using (var main = new MainForm()) {
                var bar = main.Controls.OfType<FlowLayoutPanel>().Single();
                var status = main.Controls.OfType<Label>().Single();
                Assert(bar.Controls.Count == 4 && bar.Controls[1] is ComboBox &&
                    bar.Controls[2].Text == "開啟鏡頭" && bar.Controls[3].Text == "靜音",
                    "original toolbar and control order");
                var toggle = (Button)bar.Controls[2];
                Assert(!toggle.UseVisualStyleBackColor && toggle.BackColor.GetBrightness() > .65 &&
                    toggle.ForeColor.GetBrightness() < .25, "camera button has explicit high contrast");
                var shortcuts = status.ContextMenuStrip.Items.OfType<ToolStripMenuItem>().ToArray();
                Assert(shortcuts.Select(item => item.ShortcutKeys).SequenceEqual(new[] { Keys.F2,Keys.F3 }) &&
                    shortcuts.All(item => !item.Checked),"pose controls stay in status menu and default off");
            }
            NativeEngine();
        }

        static int RenderCut(PoseDisplay display, Bitmap render, Graphics graphics, Rectangle inset, double time) {
            graphics.Clear(Color.HotPink);
            display.DrawMeme(graphics,inset,time);
            int hash=17;
            for (int y=inset.Top;y<inset.Bottom;y+=3)
                for (int x=inset.Left;x<inset.Right;x+=3)
                    hash=unchecked(hash*31+render.GetPixel(x,y).ToArgb());
            return hash;
        }

        static void PoseCuts(string directory) {
            var inset=new Rectangle(20,20,320,180);
            using (var display=new PoseDisplay(directory))
            using (var render=new Bitmap(360,220))
            using (var graphics=Graphics.FromImage(render)) {
                var impacts=new System.Collections.Generic.HashSet<int>();
                foreach (var action in new[] { "hands-up","arms-out","wave","arms-crossed" }) {
                    using (var camera=new Bitmap(640,480)) {
                        using (var source=Graphics.FromImage(camera)) source.Clear(Color.CornflowerBlue);
                        Assert(display.Show(display.Ticket(false),action,camera,false,10,true) &&
                            display.HasCut && !display.HasStill,"automatic camera cut for "+action);
                        int setup=RenderCut(display,render,graphics,inset,10);
                        Assert(render.GetPixel(35,80).ToArgb()==Color.CornflowerBlue.ToArgb() &&
                            render.GetPixel(19,80).ToArgb()==Color.HotPink.ToArgb(),"camera shot stays inside inset");
                        int impact=RenderCut(display,render,graphics,inset,11.2);
                        int end=RenderCut(display,render,graphics,inset,12.2);
                        Assert(setup!=impact && impact!=end && setup!=end && impacts.Add(impact),
                            "distinct setup, impact and payoff for "+action);
                        if(action=="wave") Assert(RenderCut(display,render,graphics,inset,10.8)!=impact,
                            "wave echoes build over successive beats");
                        display.Advance(13.64);
                        Assert(display.HasCut,"cut stays up through its final caption");
                        display.Advance(13.65);
                        Assert(!display.HasMeme,"cut returns to idle at its duration");
                        display.Show(display.Ticket(false),action,camera,true,20,false);
                        Assert(RenderCut(display,render,graphics,inset,20)==end &&
                            RenderCut(display,render,graphics,inset,21.2)==end,"reduced motion holds the payoff");
                    }
                    Assert(RenderCut(display,render,graphics,inset,22.2)==RenderCut(display,render,graphics,inset,20),
                        "cut owns its camera frame after the snapshot is disposed");
                }
                display.BeginOriginal();
                Assert(!display.HasCut,"an original cut preempts a pose cut");
            }
        }

        static void NativeEngine() {
            Exception failure = null;
            using (var form = new Form { Opacity=0, ShowInTaskbar=false })
            using (var timer = new Timer { Interval=30000 }) {
                timer.Tick += (sender,args) => { failure=new TimeoutException("Native pose smoke test timed out."); form.Close(); };
                form.Shown += async (sender,args) => {
                    try {
                        using (var backend = new WebPoseBackend(form))
                        using (var blank = new Bitmap(640,480)) {
                            await backend.Initialize();
                            var clock = Stopwatch.StartNew();
                            for (int i = 0; i < 3; i++) {
                                var result = await backend.Analyze(blank,i*.08);
                                Assert(result.points != null && result.points.Length == 0 && result.action == null,
                                    "native bridge and real model returned empty landmarks");
                                Console.WriteLine("Pose inference: {0:F1} ms, cumulative JPEG round trips: {1:F1} ms",
                                    result.inferenceMs,clock.Elapsed.TotalMilliseconds);
                            }
                            bool scanned = false;
                            for(int i=3;i<28 && !scanned;i++) {
                                await System.Threading.Tasks.Task.Delay(100);
                                var result = await backend.Analyze(blank,i*.16);
                                if(result.drinks!=null) {
                                    Assert(result.drinks.Length==0,"real object model finds no drink container on a blank frame");
                                    scanned=true;
                                }
                            }
                            Assert(scanned,"real object model loaded in the desktop package");
                        }
                    } catch (Exception error) { failure=error; }
                    finally { if (!form.IsDisposed) form.Close(); }
                };
                timer.Start();
                Application.Run(form);
            }
            if (failure != null) throw failure;
        }
    }
}
