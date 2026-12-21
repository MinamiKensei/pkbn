using System;
using System.Collections.Generic;
using UnityEngine;

namespace PKBN.Bridge
{
    [Serializable]
    public class PkbnCheck
    {
        public string name;
        public string status;
        public int count;
        public string message;
    }

    [Serializable]
    public class PkbnReport
    {
        public bool ok = true;
        public string command;
        public List<PkbnCheck> checks = new List<PkbnCheck>();
        public string hint;

        public PkbnReport(string command)
        {
            this.command = command;
        }

        public void AddCheck(string name, string status, int count = 0, string message = null)
        {
            checks.Add(new PkbnCheck { name = name, status = status, count = count, message = message });
            if (status == "fail") ok = false;
        }

        public string ToJson() => JsonUtility.ToJson(this, true);
    }
}
