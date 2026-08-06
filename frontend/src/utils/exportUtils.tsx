/** Export utilities for query results. */

import { message, Modal } from "antd";
import { ExclamationCircleOutlined } from "@ant-design/icons";

export interface QueryColumn {
  name: string;
  dataType?: string;
}

export interface ExportOptions {
  databaseName: string;
  rows: Record<string, any>[];
  columns: QueryColumn[];
  rowCount: number;
}

/**
 * Export query results to CSV file.
 */
export const exportToCSV = (options: ExportOptions) => {
  const { databaseName, rows, columns, rowCount } = options;

  const headers = columns.map((col) => col.name);
  const csvRows = [headers.join(",")];

  rows.forEach((row) => {
    const values = headers.map((header) => {
      const value = row[header];
      if (value === null || value === undefined) return "";
      const stringValue = String(value);
      if (
        stringValue.includes(",") ||
        stringValue.includes('"') ||
        stringValue.includes("\n")
      ) {
        return `"${stringValue.replace(/"/g, '""')}"`;
      }
      return stringValue;
    });
    csvRows.push(values.join(","));
  });

  const csvContent = csvRows.join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const link = document.createElement("a");
  const timestamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, -5);
  link.href = URL.createObjectURL(blob);
  link.download = `${databaseName}_${timestamp}.csv`;
  link.click();
  URL.revokeObjectURL(link.href);
  message.success(`Exported ${rowCount} rows to CSV`);
};

/**
 * Export query results to JSON file.
 */
export const exportToJSON = (options: ExportOptions) => {
  const { databaseName, rows, rowCount } = options;

  const jsonContent = JSON.stringify(rows, null, 2);
  const blob = new Blob([jsonContent], { type: "application/json;charset=utf-8;" });
  const link = document.createElement("a");
  const timestamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, -5);
  link.href = URL.createObjectURL(blob);
  link.download = `${databaseName}_${timestamp}.json`;
  link.click();
  URL.revokeObjectURL(link.href);
  message.success(`Exported ${rowCount} rows to JSON`);
};

/**
 * Trigger export with large dataset warning.
 */
export const triggerExport = (
  format: "csv" | "json",
  options: ExportOptions,
  onExport: (format: "csv" | "json", options: ExportOptions) => void
) => {
  if (options.rows.length === 0) {
    message.warning("No data to export");
    return;
  }

  if (options.rows.length > 10000) {
    Modal.confirm({
      title: "Large Dataset Warning",
      icon: <ExclamationCircleOutlined />,
      content: `You are about to export ${options.rowCount.toLocaleString()} rows. This may take a while and consume memory. Continue?`,
      onOk: () => onExport(format, options),
    });
  } else {
    onExport(format, options);
  }
};
