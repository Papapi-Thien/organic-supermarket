/**
 * Tiện ích định dạng ngày tháng và ánh xạ màu nền cảnh báo hạn sử dụng cho bảng Lô hàng.
 */

export function formatDateVi(isoDate) {
  if (!isoDate || typeof isoDate !== "string") {
    return "";
  }
  const parts = isoDate.trim().split("-");
  if (parts.length !== 3) {
    return isoDate;
  }
  const [year, month, day] = parts;
  return `${day}/${month}/${year}`;
}

export function formatDaysRemaining(daysRemaining, expiryStatus) {
  if (expiryStatus === "depleted") {
    return "Đã hết tồn";
  }
  if (typeof daysRemaining !== "number" || Number.isNaN(daysRemaining)) {
    return "";
  }
  if (daysRemaining < 0) {
    return `Quá hạn ${Math.abs(daysRemaining)} ngày`;
  }
  if (daysRemaining === 0) {
    return "Hết hạn hôm nay";
  }
  return `Còn ${daysRemaining} ngày`;
}

export function getExpiryPresentation(expiryStatus, daysRemaining) {
  // Lô đã quá hạn nhưng còn hàng: máy chủ vẫn xếp vào nhóm "urgent",
  // nhưng tô màu đỏ riêng để phân biệt với lô còn 0–3 ngày (màu cam).
  if (
    expiryStatus === "urgent" &&
    typeof daysRemaining === "number" &&
    daysRemaining < 0
  ) {
    return {
      rowClass: "bg-[#ffdad6] border-b border-b-[#e4ede7]",
      firstCellClass: "border-l-4 border-l-[#ba1a1a]",
      skuClass: "text-[#93000a]",
      lotCodeClass: "text-[#93000a]/75",
      nameClass: "text-[#93000a] font-medium",
      metaClass: "text-[#93000a]/75",
      numberClass: "text-[#93000a]",
      daysClass: "text-[#93000a] font-semibold",
      badgeClass: "bg-[#ba1a1a] text-white",
      badgeLabel: "Đã quá hạn",
    };
  }

  if (expiryStatus === "urgent") {
    return {
      rowClass: "bg-[#ffedd5] border-b border-b-[#e4ede7]",
      firstCellClass: "border-l-4 border-l-[#ea580c]",
      skuClass: "text-[#9a3412]",
      lotCodeClass: "text-[#9a3412]/75",
      nameClass: "text-[#7c2d12] font-medium",
      metaClass: "text-[#9a3412]/80",
      numberClass: "text-[#7c2d12]",
      daysClass: "text-[#9a3412] font-semibold",
      badgeClass: "bg-[#ea580c] text-white",
      badgeLabel: "Khẩn cấp · 0–3 ngày",
    };
  }

  // Vàng hẳn (thay vì hổ phách) để không lẫn với màu cam của nhóm Khẩn cấp
  if (expiryStatus === "warning") {
    return {
      rowClass: "bg-[#fef9c3] border-b border-b-[#e4ede7]",
      firstCellClass: "border-l-4 border-l-[#eab308]",
      skuClass: "text-[#713f12]",
      lotCodeClass: "text-[#713f12]/75",
      nameClass: "text-[#422006] font-medium",
      metaClass: "text-[#713f12]/80",
      numberClass: "text-[#422006]",
      daysClass: "text-[#713f12] font-semibold",
      badgeClass: "bg-[#facc15] text-[#422006]",
      badgeLabel: "Sắp hết hạn · 4–7 ngày",
    };
  }

  if (expiryStatus === "depleted") {
    return {
      rowClass: "bg-[#eef3f0] border-b border-b-[#e4ede7]",
      firstCellClass: "border-l-4 border-l-[#6b8275]/50",
      skuClass: "text-[#476053]",
      lotCodeClass: "text-[#6b8275]",
      nameClass: "text-[#476053]",
      metaClass: "text-[#6b8275]",
      numberClass: "text-[#476053]",
      daysClass: "text-[#6b8275]",
      badgeClass: "bg-[#dce7e0] text-[#476053]",
      badgeLabel: "Đã hết hàng",
    };
  }

  // Xanh lá cùng tông màu logo AUAU Food (#204835), pha nhạt cho nền hàng
  return {
    rowClass: "bg-[#dcefe4] border-b border-b-[#e4ede7]",
    firstCellClass: "border-l-4 border-l-[#3d7a5c]",
    skuClass: "text-[#17261e]",
    lotCodeClass: "text-[#204835]/75",
    nameClass: "text-[#17261e]",
    metaClass: "text-[#204835]/80",
    numberClass: "text-[#17261e]",
    daysClass: "text-[#204835]",
    badgeClass: "bg-[#204835] text-white",
    badgeLabel: "An toàn",
  };
}
