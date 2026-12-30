import { FormField, Select } from "@/components/ui/Fields";
import { reportCopy } from "@/lib/copy";
import { ReportChannel } from "@/lib/schemas/report";

export function ChannelSelect({
  value,
  onChange,
  error,
}: {
  value: string;
  onChange: (value: string) => void;
  error?: string | undefined;
}) {
  return (
    <FormField id="report-channel" label={reportCopy.channel} error={error}>
      {(attributes) => (
        <Select
          {...attributes}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          <option value="">{reportCopy.chooseChannel}</option>
          {ReportChannel.options.map((channel) => (
            <option key={channel} value={channel}>
              {reportCopy.channels[channel]}
            </option>
          ))}
        </Select>
      )}
    </FormField>
  );
}
