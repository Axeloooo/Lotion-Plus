import React from "react";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import NotePreview from "./NotePreview";
import Sidebar from "./Sidebar";

const maliciousBody =
  '<p>hello</p><img src="x" onerror="window.__xss = true"><script>window.__xss = true</script>';

const note = {
  id: "n1",
  title: "Title",
  body: maliciousBody,
  lastModified: 1,
};

const formatDate = () => "";

test("NotePreview strips script and event handlers from note HTML", () => {
  const { container } = render(
    <MemoryRouter>
      <NotePreview formatDate={formatDate} activeNote={note} onDeleteNote={() => {}} />
    </MemoryRouter>
  );
  const preview = container.querySelector(".app-main-note-preview-text");
  expect(preview.innerHTML).toContain("<p>hello</p>");
  expect(preview.querySelector("script")).toBeNull();
  expect(preview.querySelector("[onerror]")).toBeNull();
});

test("Sidebar strips script and event handlers from note previews", () => {
  const { container } = render(
    <MemoryRouter>
      <Sidebar
        formatDate={formatDate}
        sidebar={true}
        notes={[{ ...note, body: '<img src="x" onerror="window.__xss = true">' }]}
        onAddNote={() => {}}
        activeNote={false}
        setActiveNote={() => {}}
      />
    </MemoryRouter>
  );
  const preview = container.querySelector(".sidebar-note-body");
  expect(preview.querySelector("[onerror]")).toBeNull();
  expect(preview.querySelector("script")).toBeNull();
});
