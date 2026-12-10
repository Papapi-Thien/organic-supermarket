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

export function getExpiryPresentation(expiryStatus) {
  if (expiryStatus === "urgent") {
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
      badgeLabel: "Khẩn cấp · ≤ 3 ngày",
    };
  }

  if (expiryStatus === "warning") {
    return {
      rowClass: "bg-[#fef3c7] border-b border-b-[#e4ede7]",
      firstCellClass: "border-l-4 border-l-[#d97706]",
      skuClass: "text-[#78350f]",
      lotCodeClass: "text-[#78350f]/75",
      nameClass: "text-[#451a03] font-medium",
      metaClass: "text-[#78350f]/80",
      numberClass: "text-[#451a03]",
      daysClass: "text-[#78350f] font-semibold",
      badgeClass: "bg-[#b45309] text-white",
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

  return {
    rowClass:
      "bg-white hover:bg-[#f3f7f4] border-b border-b-[#e4ede7]",
    firstCellClass: "border-l-4 border-l-transparent",
    skuClass: "text-[#17261e]",
    lotCodeClass: "text-[#5b7467]",
    nameClass: "text-[#17261e]",
    metaClass: "text-[#476053]",
    numberClass: "text-[#17261e]",
    daysClass: "text-[#476053]",
    badgeClass: "bg-[#e8f0eb] text-[#204835]",
    badgeLabel: "An toàn",
  };
}
