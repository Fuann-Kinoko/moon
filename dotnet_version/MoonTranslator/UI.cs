using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using Newtonsoft.Json;

namespace MoonTranslator
{
    public class UI : Form
    {
        public static UI Instance;

        // 容器
        private FlowLayoutPanel flowPanel;
        private Panel leftPanel;
        private Panel topPanel;
        private Panel bottomPanel;

        // 控件
        private Button btnSave;
        private Label lblStatus;
        private CheckBox chkGodMode;
        private CheckBox chkAutoFollow;

        private TrackBar trackSpeed;
        private Label lblSpeedValue;
        private TrackBar trackTimeScale;
        private Label lblTimeScale;

        // 颜色定义
        private readonly Color clrBackground = Color.FromArgb(245, 245, 247); // 整体背景灰
        private readonly Color clrCard = Color.White;                       // 卡片白
        private readonly Color clrSidebar = Color.FromArgb(250, 250, 250);   // 侧边栏
        private readonly Color clrTextMeta = Color.Gray;                    // 元数据文字
        private readonly Color clrAccent = Color.FromArgb(0, 122, 255);       // 强调色(蓝)
        private readonly Color clrDanger = Color.FromArgb(255, 59, 48);       // 警告色(红)

        private Dictionary<string, Panel> activeWidgets = new Dictionary<string, Panel>();
        private const int MAX_UI_ITEMS = 50;

        public UI()
        {
            Instance = this;
            InitializeComponent();
        }

        private void InitializeComponent()
        {
            this.Text = "Moon Translator";
            this.Size = new Size(900, 700);
            this.MinimumSize = new Size(700, 500);
            this.Font = new Font("Segoe UI", 9F, FontStyle.Regular);
            this.BackColor = clrBackground;

            bottomPanel = new Panel {
                Dock = DockStyle.Bottom,
                Height = 56,
                BackColor = Color.White,
                Padding = new Padding(15, 10, 15, 10)
            };
            Panel bottomBorder = new Panel { Dock = DockStyle.Top, Height = 1, BackColor = Color.LightGray };
            bottomPanel.Controls.Add(bottomBorder);

            btnSave = new Button {
                Text = "Save Changes (Ctrl+S)",
                Dock = DockStyle.Right,
                Width = 140,
                BackColor = clrAccent,
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Cursor = Cursors.Hand,
                Font = new Font("Segoe UI", 9, FontStyle.Bold)
            };
            btnSave.FlatAppearance.BorderSize = 0;
            btnSave.Click += (s, e) => SaveData();

            lblStatus = new Label {
                Text = "Ready",
                Dock = DockStyle.Fill,
                AutoSize = false,
                TextAlign = ContentAlignment.MiddleRight,
                ForeColor = Color.DimGray,
                Padding = new Padding(0, 0, 15, 0)
            };

            bottomPanel.Controls.Add(lblStatus);
            bottomPanel.Controls.Add(btnSave);


            leftPanel = new Panel {
                Dock = DockStyle.Left,
                Width = 160,
                BackColor = clrSidebar,
                Padding = new Padding(10)
            };
            Panel leftBorder = new Panel { Dock = DockStyle.Right, Width = 1, BackColor = Color.LightGray };
            leftPanel.Controls.Add(leftBorder);

            Label lblTitle = new Label {
                Text = "SETTINGS",
                Dock = DockStyle.Top,
                Height = 30,
                ForeColor = Color.Silver,
                Font = new Font("Segoe UI", 8, FontStyle.Bold),
                TextAlign = ContentAlignment.BottomLeft
            };

            Panel pnlGod = new Panel { Dock = DockStyle.Top, Height = 50, Margin = new Padding(0, 5, 0, 5) };
            chkGodMode = new CheckBox {
                Text = "God Mode",
                Checked = Config.GodMode,
                Dock = DockStyle.Fill,
                ForeColor = clrDanger,
                Font = new Font("Segoe UI", 10, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            chkGodMode.CheckedChanged += (s, e) => {
                Config.GodMode = chkGodMode.Checked;
                // chkGodMode.Text = chkGodMode.Checked ? "GOD ACTIVATED" : "God Mode";
            };
            pnlGod.Controls.Add(chkGodMode);

            chkAutoFollow = new CheckBox {
                Text = "Auto Scroll",
                Checked = true,
                Dock = DockStyle.Top,
                Height = 30,
                Cursor = Cursors.Hand
            };

            leftPanel.Controls.Add(chkAutoFollow);
            leftPanel.Controls.Add(pnlGod);
            leftPanel.Controls.Add(lblTitle);


            topPanel = new Panel {
                Dock = DockStyle.Top,
                Height = 85,
                BackColor = Color.White,
                Padding = new Padding(20, 10, 20, 0)
            };
            Panel topBorder = new Panel { Dock = DockStyle.Bottom, Height = 1, BackColor = Color.LightGray };
            topPanel.Controls.Add(topBorder);

            TableLayoutPanel topSplit = new TableLayoutPanel {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 1
            };
            topSplit.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50F));
            topSplit.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50F));

            // 左边：速度
            Panel pnlSpeed = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10, 0, 10, 0) };
            lblSpeedValue = new Label {
                Text = $"Player Speed: {Config.PlayerSpeedMultiplier:0.0}x",
                Dock = DockStyle.Top,
                Height = 24,
                TextAlign = ContentAlignment.MiddleCenter,
                Font = new Font("Segoe UI", 9, FontStyle.Bold)
            };
            trackSpeed = new TrackBar {
                Minimum = 5, Maximum = 30, Value = (int)(Config.PlayerSpeedMultiplier * 10),
                TickFrequency = 5, Dock = DockStyle.Top, Height = 30
            };
            trackSpeed.Scroll += (s, e) => {
                float val = trackSpeed.Value / 10.0f;
                Config.PlayerSpeedMultiplier = val;
                lblSpeedValue.Text = $"Player Speed: {val:0.0}x";
            };
            pnlSpeed.Controls.Add(trackSpeed);
            pnlSpeed.Controls.Add(lblSpeedValue);

            // 右边：时间
            Panel pnlTime = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10, 0, 10, 0) };
            lblTimeScale = new Label {
                Text = $"Time Scale: {Config.TimeScale:0.0}x",
                Dock = DockStyle.Top,
                Height = 24,
                TextAlign = ContentAlignment.MiddleCenter,
                ForeColor = clrAccent,
                Font = new Font("Segoe UI", 9, FontStyle.Bold)
            };
            trackTimeScale = new TrackBar {
                Minimum = 1, Maximum = 50, Value = (int)(Config.TimeScale * 10),
                TickFrequency = 10, Dock = DockStyle.Top, Height = 30
            };
            trackTimeScale.Scroll += (s, e) => {
                float val = trackTimeScale.Value / 10.0f;
                Config.TimeScale = val;
                lblTimeScale.Text = $"Time Scale: {val:0.0}x";
            };
            pnlTime.Controls.Add(trackTimeScale);
            pnlTime.Controls.Add(lblTimeScale);

            topSplit.Controls.Add(pnlSpeed, 0, 0);
            topSplit.Controls.Add(pnlTime, 1, 0);
            topPanel.Controls.Add(topSplit);


            flowPanel = new FlowLayoutPanel {
                Dock = DockStyle.Fill,
                AutoScroll = true,
                FlowDirection = FlowDirection.TopDown,
                WrapContents = false,
                BackColor = clrBackground,
                Padding = new Padding(20)
            };
            flowPanel.SizeChanged += (s, e) => {
                foreach (Control c in flowPanel.Controls)
                    c.Width = flowPanel.ClientSize.Width - 45;
            };

            this.Controls.Add(flowPanel);
            this.Controls.Add(topPanel);
            this.Controls.Add(leftPanel);
            this.Controls.Add(bottomPanel);
        }

        public void OnHit(string type, string key)
        {
            if (this.InvokeRequired) { this.BeginInvoke(new Action(() => OnHit(type, key))); return; }

            lock (Config.DataLock)
            {
                if (chkAutoFollow != null && !chkAutoFollow.Checked) return;
                if (!Config.KeyMap.ContainsKey(key)) return;

                if (activeWidgets.ContainsKey(key))
                {
                    Panel existing = activeWidgets[key];
                    if (flowPanel.Controls.Contains(existing))
                    {
                        flowPanel.Controls.SetChildIndex(existing, 0);
                        existing.BackColor = Color.FromArgb(255, 255, 230);
                        Task.Delay(300).ContinueWith(t => this.BeginInvoke(new Action(()=> existing.BackColor = clrCard)));
                        return;
                    }
                    else
                    {
                        activeWidgets.Remove(key);
                    }
                }

                var entry = Config.KeyMap[key];
                Panel p = CreateWidget(key, entry);

                flowPanel.Controls.Add(p);
                flowPanel.Controls.SetChildIndex(p, 0);
                activeWidgets[key] = p;

                if (flowPanel.Controls.Count > MAX_UI_ITEMS)
                {
                    Control last = flowPanel.Controls[flowPanel.Controls.Count - 1];
                    if (last.Tag is string k && activeWidgets.ContainsKey(k)) activeWidgets.Remove(k);
                    flowPanel.Controls.Remove(last);
                    last.Dispose();
                }
            }
        }

        private Panel CreateWidget(string key, TranslationEntry entry)
        {
            Panel p = new Panel {
                Width = flowPanel.ClientSize.Width - 45,
                Height = 140,
                BackColor = clrCard,
                Margin = new Padding(0, 0, 0, 15),
                Tag = key,
                Padding = new Padding(1)
            };

            Label lblId = new Label {
                Text = $"ID: {key}",
                Dock = DockStyle.Top,
                Height = 20,
                BackColor = Color.Transparent,
                ForeColor = clrTextMeta,
                Font = new Font("Consolas", 7.5F),
                TextAlign = ContentAlignment.BottomLeft,
                Padding = new Padding(10, 0, 0, 2)
            };

            TextBox txtTrans = new TextBox {
                Text = string.IsNullOrEmpty(entry.Translation) ? entry.Text : entry.Translation,
                Dock = DockStyle.Fill,
                Multiline = true,
                ScrollBars = ScrollBars.Vertical,
                Font = new Font("Microsoft YaHei", 11),
                BackColor = string.IsNullOrEmpty(entry.Translation) ? Color.White : Color.FromArgb(240, 248, 255),
                Tag = "TRANS_BOX",
                BorderStyle = BorderStyle.None,
                Margin = new Padding(10)
            };
            Panel pnlTrans = new Panel { Dock = DockStyle.Fill, Padding = new Padding(10), BackColor = Color.Transparent };
            pnlTrans.Controls.Add(txtTrans);

            TextBox txtOrig = new TextBox {
                Text = entry.Text,
                Dock = DockStyle.Top,
                Multiline = true,
                Height = 40,
                ReadOnly = true,
                BackColor = Color.FromArgb(248, 248, 248),
                ForeColor = Color.DimGray,
                ScrollBars = ScrollBars.None,
                BorderStyle = BorderStyle.None
            };
            Panel pnlOrig = new Panel { Dock = DockStyle.Top, Height = 50, Padding = new Padding(10, 5, 10, 5) };
            pnlOrig.Controls.Add(txtOrig);

            Panel separator = new Panel { Dock = DockStyle.Top, Height = 1, BackColor = Color.FromArgb(240, 240, 240) };


            txtTrans.KeyDown += (s, e) => {
                if (e.Control && e.KeyCode == Keys.S) {
                    SaveData();
                    e.SuppressKeyPress = true;
                }
            };

            p.Controls.Add(pnlTrans);
            p.Controls.Add(separator);
            p.Controls.Add(pnlOrig);
            p.Controls.Add(lblId);

            return p;
        }

        private void SyncUiToMemory()
        {
            lock (Config.DataLock)
            {
                foreach (Control c in flowPanel.Controls)
                {
                    if (c is Panel p && p.Tag is string key)
                    {
                        if (Config.KeyMap.ContainsKey(key))
                        {
                            var entry = Config.KeyMap[key];
                            foreach(Control child in p.Controls)
                            {
                                if (child is Panel pnl)
                                {
                                    foreach(Control grandChild in pnl.Controls)
                                    {
                                        if (grandChild is TextBox tb && (string)tb.Tag == "TRANS_BOX")
                                        {
                                            string val = tb.Text;
                                            string original = entry.Text;
                                            if (string.IsNullOrEmpty(val) || val == original)
                                                entry.Translation = "";
                                            else
                                                entry.Translation = val;
                                            goto Found;
                                        }
                                    }
                                }
                            }
                            Found:;
                        }
                    }
                }
            }
        }

        private void SaveData()
        {
            try
            {
                SyncUiToMemory();
                lock (Config.DataLock)
                {
                    string json = JsonConvert.SerializeObject(Config.RawEntries, Formatting.Indented);
                    File.WriteAllText(Config.INPUT_JSON, json, System.Text.Encoding.UTF8);
                }

                lblStatus.Text = $"Saved at {DateTime.Now:HH:mm:ss}";
                lblStatus.ForeColor = Color.Green;

                btnSave.BackColor = Color.FromArgb(40, 167, 69); // Green
                Task.Delay(300).ContinueWith(t => this.BeginInvoke(new Action(()=> btnSave.BackColor = clrAccent)));
            }
            catch (Exception ex)
            {
                MessageBox.Show("Save Failed: " + ex.Message);
            }
        }
    }
}