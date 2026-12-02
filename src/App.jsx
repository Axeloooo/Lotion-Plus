import React from "react";
import "./App.css";
import Main from "./components/Main";
import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import { useState, useEffect } from "react";
import uuid from "react-uuid";
import NoteEditor from "./components/NoteEditor";
import NotePreview from "./components/NotePreview";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { GoogleLogin, googleLogout } from "@react-oauth/google";
import { decodeIdToken, isExpired } from "./auth";

// Google ID token from the last sign-in, if it is still valid.
const storedIdToken = () => {
  localStorage.removeItem("user"); // access token stored by older versions
  const token = localStorage.getItem("idToken");
  if (token && !isExpired(decodeIdToken(token))) {
    return token;
  }
  localStorage.removeItem("idToken");
  return null;
};

function App() {
  const [sidebar, setSidebar] = useState(true);
  const [notes, setNotes] = useState([]);
  const [activeNote, setActiveNote] = useState(false);
  const [idToken, setIdToken] = useState(storedIdToken);
  const profile = idToken ? decodeIdToken(idToken) : null;

  const options = {
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "numeric",
    minute: "numeric",
  };

  const formatDate = (when) => {
    const formatted = new Date(when).toLocaleString("en-US", options);
    if (formatted === "Invalid Date") {
      return "";
    }
    return formatted;
  };

  const logOut = () => {
    googleLogout();
    localStorage.removeItem("idToken");
    setIdToken(null);
    setNotes([]);
  };

  // The Lambdas identify the user from the verified ID token, not from any
  // email in the URL. An expired or rejected token signs the user out.
  const callLambda = async (url, options = {}) => {
    const res = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${idToken}`,
      },
    });
    if (res.status === 401) {
      logOut();
    }
    return res;
  };

  useEffect(() => {
    if (idToken) {
      const fetchData = async () => {
        const res = await callLambda(import.meta.env.REACT_APP_GET_LAMBDA_URL);
        if (res.ok) {
          setNotes(await res.json());
        }
      };
      fetchData();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idToken]);

  const onAddNote = async () => {
    const newNote = {
      id: uuid(),
      title: "Untitled Note",
      body: "",
      lastModified: Date.now(),
    };

    setNotes([newNote, ...notes]);
    setActiveNote(newNote.id);
  };

  const onUpdateNote = async (updatedNote) => {
    const updatedNotesArray = notes.map((note) => {
      if (note.id === activeNote) {
        return updatedNote;
      }
      return note;
    });

    setNotes(updatedNotesArray);
    await callLambda(
      `${import.meta.env.REACT_APP_POST_LAMBDA_URL}?id=${encodeURIComponent(
        updatedNote.id
      )}`,
      {
        method: "POST",
        body: JSON.stringify(updatedNote),
      }
    );
  };

  const onDeleteNote = async (idToDelete) => {
    const answer = window.confirm("Are you sure?");
    if (answer) {
      await callLambda(
        `${import.meta.env.REACT_APP_DELETE_LAMBDA_URL}?id=${encodeURIComponent(
          idToDelete
        )}`,
        { method: "DELETE" }
      );
      setNotes(notes.filter((note) => note.id !== idToDelete));
      setActiveNote(false);
    }
  };

  const getActiveNote = () => {
    return notes.find((note) => note.id === activeNote);
  };

  const toggleSidebar = () => {
    setSidebar((prevState) => !prevState);
  };

  const onLogin = (response) => {
    // response.credential is the Google ID token (a JWT) for this app.
    setIdToken(response.credential);
    localStorage.setItem("idToken", response.credential);
  };

  return (
    <div className="app-container">
      <BrowserRouter>
        {idToken ? (
          <>
            <Header
              profile={profile}
              logout={logOut}
              openSidebar={toggleSidebar}
            />
            <Sidebar
              formatDate={formatDate}
              sidebar={sidebar}
              notes={notes}
              onAddNote={onAddNote}
              activeNote={activeNote}
              setActiveNote={setActiveNote}
            />
            <Routes>
              <Route path="/" element={<Main />} />
              <Route
                path="/notes/:id"
                element={
                  <NotePreview
                    formatDate={formatDate}
                    activeNote={getActiveNote()}
                    onDeleteNote={onDeleteNote}
                  />
                }
              />
              <Route
                path="/notes/:id/edit"
                element={
                  <NoteEditor
                    sidebar={sidebar}
                    activeNote={getActiveNote()}
                    onUpdateNote={onUpdateNote}
                    onDeleteNote={onDeleteNote}
                  />
                }
              />
            </Routes>
          </>
        ) : (
          <>
            <Header logout={logOut} openSidebar={toggleSidebar} />
            <div className="google-login-container">
              <GoogleLogin
                onSuccess={onLogin}
                onError={() => console.log("Login Failed")}
                text="signin_with"
              />
            </div>
          </>
        )}
      </BrowserRouter>
    </div>
  );
}

export default App;
