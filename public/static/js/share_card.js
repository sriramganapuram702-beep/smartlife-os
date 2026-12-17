/* Shareable 7 / 14 / 30-Day Streak Progress Card Generator for WhatsApp & Instagram Story */
(function () {
  window.SmartLifeShare = {
    generateStreakCard: function (userName, streakDays, unlockedCount) {
      const canvas = document.getElementById("sl-share-canvas");
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      const w = 1080;
      const h = 1350;
      canvas.width = w;
      canvas.height = h;

      // Gradient background
      const grad = ctx.createLinearGradient(0, 0, w, h);
      grad.addColorStop(0, "#1e1b4b");
      grad.addColorStop(0.5, "#4f46e5");
      grad.addColorStop(1, "#06b6d4");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);

      // Glass card
      ctx.fillStyle = "rgba(255, 255, 255, 0.12)";
      ctx.beginPath();
      ctx.roundRect(80, 120, w - 160, h - 240, 48);
      ctx.fill();

      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 46px Inter, sans-serif";
      ctx.fillText("SMARTLIFE OS", 150, 240);

      ctx.fillStyle = "rgba(255,255,255,0.8)";
      ctx.font = "32px Inter, sans-serif";
      ctx.fillText("One Platform. Your Entire Life.", 150, 295);

      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 220px Inter, sans-serif";
      ctx.fillText(`${streakDays}d`, 150, 620);

      ctx.font = "bold 54px Inter, sans-serif";
      ctx.fillText("Consistency Streak", 150, 700);

      ctx.fillStyle = "rgba(255,255,255,0.9)";
      ctx.font = "38px Inter, sans-serif";
      ctx.fillText(`Achieved by ${userName}`, 150, 840);
      ctx.fillText(`${unlockedCount} Milestones Unlocked`, 150, 910);

      ctx.fillStyle = "rgba(255,255,255,0.7)";
      ctx.font = "28px Inter, sans-serif";
      ctx.fillText(`Recorded ${window.SmartLife.getLocalDate()}`, 150, 1130);

      const previewImg = document.getElementById("sl-share-preview");
      const downloadBtn = document.getElementById("sl-share-download");
      const dataUrl = canvas.toDataURL("image/png");
      if (previewImg) {
        previewImg.src = dataUrl;
        previewImg.classList.remove("d-none");
      }
      if (downloadBtn) {
        downloadBtn.href = dataUrl;
        downloadBtn.download = `smartlife-streak-${streakDays}d.png`;
        downloadBtn.classList.remove("d-none");
      }
    },

    shareWhatsApp: function (userName, streakDays) {
      const msg = encodeURIComponent(
        `I just hit a ${streakDays}-day consistency streak on SmartLife OS! Tracking my tasks, habits, wellness, and goals every day.`
      );
      window.open(`https://wa.me/?text=${msg}`, "_blank", "noopener");
    },
  };
})();
