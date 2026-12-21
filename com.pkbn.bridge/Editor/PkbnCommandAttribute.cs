using System;

namespace PKBN.Bridge
{
    /// <summary>
    /// Marks a static Editor method as a custom PKBN kit command.
    /// Signature: public static string MyCommand(string payloadJson)
    /// </summary>
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = false)]
    public sealed class PkbnCommandAttribute : Attribute
    {
        public string Name { get; }

        public PkbnCommandAttribute(string name)
        {
            Name = name;
        }
    }
}
